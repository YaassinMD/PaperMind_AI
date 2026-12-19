import re
import json
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.logging import logger
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.rag_schemas import (
    SourceCitation,
    ChatResponse,
    DocumentSummaryResponse,
    SummaryContent,
    CompareResponse,
    ComparisonDimensions,
    DocumentMetadataBrief,
    QuizResponse,
    QuizQuestionItem,
)
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store
from app.services.ollama_service import (
    ollama_service,
    OllamaError,
    OllamaConnectionError,
    OllamaModelNotFoundError,
)


def extract_json_from_llm_response(text: str) -> Any:
    """Extract the first complete JSON value from an LLM response."""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("LLM returned an empty response.")

    # Remove a surrounding Markdown code fence, if present.
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, count=1, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned, count=1)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Tolerate short prose before/after a valid JSON object or array.
        decoder = json.JSONDecoder()
        for index, char in enumerate(cleaned):
            if char not in "[{":
                continue
            try:
                value, _end = decoder.raw_decode(cleaned[index:])
                return value
            except json.JSONDecodeError:
                continue

    raise ValueError(f"Failed to extract valid JSON from LLM output: {cleaned[:200]!r}")


class RAGService:
    """Retrieval, grounded generation, comparison and quiz orchestration."""

    def _resolve_correct_answer(self, raw_answer: Any, options: List[str]) -> str:
        """Map a raw correct answer to one of the provided option strings.

        Acceptable formats:
        - Exact match to an option (case‑insensitive, trimmed).
        - Single letters A‑D (or a‑d) optionally followed by punctuation.
        - Letter with the option text (e.g., "A. Option text").
        """
        answer = str(raw_answer).strip()
        # Direct match to an option
        for opt in options:
            if answer.lower() == opt.strip().lower():
                return opt

        # Normalize answer for single‑letter cases
        label_match = re.fullmatch(r"(?i)^[ABCD][)\.:\s-]*$", answer)
        if label_match:
            label = answer[0].upper()
            idx = "ABCD".index(label)
            if idx < len(options):
                return options[idx]

        # Letter plus option text (e.g., "A Option text")
        prefix_match = re.match(r"(?i)^(?P<label>[ABCD])[)\.:\s-]+(?P<rest>.+)$", answer)
        if prefix_match:
            label = prefix_match.group("label").upper()
            rest = prefix_match.group("rest").strip().lower()
            idx = "ABCD".index(label)
            if idx < len(options) and rest == options[idx].strip().lower():
                return options[idx]

        raise ValueError(f"Unable to resolve correct answer '{raw_answer}' to any option")

    def answer_chat(
        self,
        question: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> ChatResponse:
        """
        Grounded cross-document Question Answering pipeline:
        Question -> Embedding -> FAISS retrieval -> Context construction -> Ollama -> Answer + citations
        """
        # 1. Embed query
        query_vec = embedding_service.embed_query(question)

        # 2. Vector search in FAISS
        matched_chunks = vector_store.search(
            query_embedding=query_vec,
            top_k=top_k,
            document_ids=document_ids,
        )

        # Build citations strictly from backend metadata
        citations: List[SourceCitation] = [
            SourceCitation(
                document_id=chunk["document_id"],
                filename=chunk["filename"],
                page_number=chunk["page_number"],
                chunk_id=chunk["chunk_id"],
                excerpt=chunk["text"][:280] + ("..." if len(chunk["text"]) > 280 else ""),
                similarity_score=round(chunk.get("similarity_score", 0.0), 4),
            )
            for chunk in matched_chunks
        ]

        # Handle empty knowledge base or 0 matches
        if not matched_chunks:
            return ChatResponse(
                question=question,
                answer="No relevant passages were found in the selected documents to answer this question. Please upload relevant research papers or broaden your document selection.",
                citations=[],
                model_used=settings.OLLAMA_MODEL,
            )

        # 3. Construct Context with strict source separation
        context_blocks = []
        for i, c in enumerate(matched_chunks, start=1):
            context_blocks.append(
                f"[Source {i} | Document: '{c['filename']}', Page {c['page_number']}]\n{c['text']}"
            )
        context_str = "\n\n".join(context_blocks)

        # 4. Construct Prompt
        system_prompt = (
            "You are PaperMind AI, an intelligent academic research assistant.\n"
            "Answer the user's question based STRICTLY and ONLY on the provided research paper passages below.\n"
            "- Do not extrapolate, assume, or fabricate any facts not directly supported by the text.\n"
            "- If the provided passages do not contain enough information to fully answer the question, explicitly state: "
            "'The provided document passages do not contain sufficient evidence to answer this question.'\n"
            "- Never fabricate page citations or external citations; source citations are automatically handled by the system."
        )

        user_content = (
            f"User Question:\n{question}\n\n"
            f"--- SUPPLIED RESEARCH EVIDENCE ---\n{context_str}\n\n"
            f"Provide a clear, factual, and well-structured answer grounded entirely in the passages above:"
        )

        # 5. Call Ollama
        llm_response = ollama_service.chat(
            messages=[{"role": "user", "content": user_content}],
            system_prompt=system_prompt,
            temperature=0.1,
        )

        return ChatResponse(
            question=question,
            answer=llm_response,
            citations=citations,
            model_used=settings.OLLAMA_MODEL,
        )

    def summarize_document(
        self,
        document_id: str,
        db: Session,
    ) -> DocumentSummaryResponse:
        """Summarize a document with bounded, size-aware Ollama requests.

        Short documents use one synthesis call. Longer documents use a compact
        map/reduce flow with character-bounded batches to avoid excessive serial
        requests and oversized prompts. Source citations are built from real DB
        chunks, never from LLM-generated page numbers.
        """
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            raise ValueError(f"Document with ID '{document_id}' not found.")

        if doc.status != DocumentStatus.READY.value:
            raise ValueError(
                f"Cannot summarize document '{doc.original_filename}'. Status is '{doc.status}': "
                f"{doc.error_message or 'No extractable text.'}"
            )

        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
            .all()
        )
        if not chunks:
            raise ValueError("No text chunks found for this document.")

        # Keep page labels with text so the model can reason about document order.
        page_blocks = [
            f"[Page {int(chunk.page_number)}]\n{chunk.text.strip()}"
            for chunk in chunks
            if chunk.text and chunk.text.strip()
        ]
        if not page_blocks:
            raise ValueError("The selected document contains no extractable text.")

        all_text = "\n\n".join(page_blocks)
        direct_limit_chars = 9000
        batch_limit_chars = 7000
        batch_limit_chunks = 8
        map_timeout_seconds = 90.0
        final_timeout_seconds = 120.0

        def build_summary_prompt(evidence: str, is_final: bool) -> str:
            return (
                f"Prepare a faithful research-paper summary for '{doc.original_filename}'.\n\n"
                "Use only the supplied document evidence. Do not infer missing methods, results, datasets, "
                "or limitations. If a detail is not present, say it is not specified.\n\n"
                f"DOCUMENT EVIDENCE:\n{evidence}\n\n"
                "Return one JSON object with exactly these fields:\n"
                '{"research_objective":"...",'
                '"methodology":"...",'
                '"main_findings":["..."],'
                '"important_concepts":["..."],'
                '"limitations":"... or null"}\n'
                "Keep the summary concise but informative. main_findings and important_concepts must be arrays of strings. "
                "Return JSON only, without markdown fences or extra prose."
            )

        try:
            if len(all_text) <= direct_limit_chars:
                logger.info(
                    "Summarizing document %s with single-pass mode (%s chunks, %s chars)",
                    document_id,
                    len(page_blocks),
                    len(all_text),
                )
                raw_output = ollama_service.chat(
                    messages=[{"role": "user", "content": build_summary_prompt(all_text, True)}],
                    system_prompt=(
                        "You are an academic research analyst. Produce a precise, evidence-grounded "
                        "structured summary. Never invent facts."
                    ),
                    format="json",
                    temperature=0.1,
                    timeout_seconds=final_timeout_seconds,
                )
            else:
                # Build batches by both character budget and chunk count. This is
                # more predictable than a fixed four-chunk batch for varied PDFs.
                batches = []
                current = []
                current_chars = 0
                for chunk, block in zip(
                    [c for c in chunks if c.text and c.text.strip()], page_blocks
                ):
                    extra_chars = len(block) + (2 if current else 0)
                    if current and (
                        current_chars + extra_chars > batch_limit_chars
                        or len(current) >= batch_limit_chunks
                    ):
                        batches.append(current)
                        current = []
                        current_chars = 0
                        extra_chars = len(block)
                    current.append((chunk, block))
                    current_chars += extra_chars
                if current:
                    batches.append(current)

                logger.info(
                    "Summarizing document %s with %s bounded batches (%s chunks, %s chars)",
                    document_id,
                    len(batches),
                    len(page_blocks),
                    len(all_text),
                )

                intermediate_notes = []
                for batch_index, batch in enumerate(batches, start=1):
                    batch_text = "\n\n".join(block for _chunk, block in batch)
                    page_start = min(int(chunk.page_number) for chunk, _block in batch)
                    page_end = max(int(chunk.page_number) for chunk, _block in batch)
                    map_prompt = (
                        f"Extract concise factual research notes from section {batch_index}/{len(batches)} "
                        f"of '{doc.original_filename}' (pages {page_start}-{page_end}).\n\n"
                        f"{batch_text}\n\n"
                        "Capture only information explicitly supported by this section: research objective, "
                        "methodology, datasets, models, findings, concepts and stated limitations. "
                        "Use short bullet points. Preserve page references when useful. Do not invent details."
                    )
                    logger.info(
                        "Summarization document %s: processing batch %s/%s (%s chars)",
                        document_id,
                        batch_index,
                        len(batches),
                        len(batch_text),
                    )
                    try:
                        note = ollama_service.chat(
                            messages=[{"role": "user", "content": map_prompt}],
                            system_prompt=(
                                "You are an academic research analyst. Extract concise, factual notes "
                                "from the supplied text only."
                            ),
                            temperature=0.1,
                            timeout_seconds=map_timeout_seconds,
                        )
                    except OllamaError as exc:
                        logger.error(
                            "Summarization failed for document %s at batch %s/%s: %s",
                            document_id,
                            batch_index,
                            len(batches),
                            exc,
                        )
                        raise ValueError(
                            f"Summary generation failed while processing section {batch_index} "
                            f"of {len(batches)}: {exc}"
                        ) from exc
                    if not note.strip():
                        raise ValueError(
                            f"Ollama returned an empty summary for section {batch_index}."
                        )
                    intermediate_notes.append(
                        f"Section {batch_index} (pages {page_start}-{page_end}):\n{note.strip()}"
                    )

                combined_notes = "\n\n".join(intermediate_notes)
                raw_output = ollama_service.chat(
                    messages=[{"role": "user", "content": build_summary_prompt(combined_notes, True)}],
                    system_prompt=(
                        "You are an academic research analyst. Synthesize the supplied section notes "
                        "without adding unsupported claims. Return valid JSON only."
                    ),
                    format="json",
                    temperature=0.1,
                    timeout_seconds=final_timeout_seconds,
                )
        except OllamaError as exc:
            logger.error("Ollama summarization error for document %s: %s", document_id, exc)
            raise ValueError(f"Summary generation failed: {exc}") from exc

        try:
            parsed_json = extract_json_from_llm_response(raw_output)
            if not isinstance(parsed_json, dict):
                raise ValueError("The model returned a JSON value, but a summary object was expected.")

            research_objective = parsed_json.get("research_objective")
            methodology = parsed_json.get("methodology")
            main_findings = parsed_json.get("main_findings")
            important_concepts = parsed_json.get("important_concepts")
            limitations = parsed_json.get("limitations")

            if isinstance(main_findings, str):
                main_findings = [line.strip(" -•\t") for line in main_findings.splitlines() if line.strip(" -•\t")]
            if isinstance(important_concepts, str):
                important_concepts = [item.strip() for item in re.split(r"[,;\n]", important_concepts) if item.strip()]

            summary_content = SummaryContent(
                research_objective=str(research_objective or "Not explicitly stated in the document."),
                methodology=str(methodology or "Not specified in the document."),
                main_findings=main_findings if isinstance(main_findings, list) else [],
                important_concepts=important_concepts if isinstance(important_concepts, list) else [],
                limitations=(str(limitations) if limitations not in (None, "", "null") else None),
            )
        except (ValueError, TypeError, KeyError) as exc:
            logger.error("Invalid structured summary for document %s: %s", document_id, exc)
            raise ValueError(f"The model could not produce a valid structured summary: {exc}") from exc

        # Cite real chunks sampled across the document (beginning, middle, end).
        nonempty_chunks = [c for c in chunks if c.text and c.text.strip()]
        sample_indices = sorted({0, len(nonempty_chunks) // 2, len(nonempty_chunks) - 1})
        sample_chunks = [nonempty_chunks[index] for index in sample_indices]
        citations = [
            SourceCitation(
                document_id=doc.id,
                filename=doc.original_filename,
                page_number=int(chunk.page_number),
                chunk_id=chunk.id,
                excerpt=chunk.text[:250] + ("..." if len(chunk.text) > 250 else ""),
            )
            for chunk in sample_chunks
        ]

        logger.info(
            "Completed summary for document %s (%s chunks, %s citations)",
            document_id,
            len(chunks),
            len(citations),
        )
        return DocumentSummaryResponse(
            document_id=doc.id,
            filename=doc.original_filename,
            summary=summary_content,
            page_count=doc.page_count,
            chunk_count=doc.chunk_count,
            citations=citations,
        )

    def compare_documents(
        self,
        doc_id_1: str,
        doc_id_2: str,
        db: Session,
    ) -> CompareResponse:
        """
        Comparative analysis of two research papers across 7 dimensions:
        Objectives, Methodologies, Models & Algorithms, Datasets, Results, Strengths, Limitations.
        """
        doc1 = db.query(Document).filter(Document.id == doc_id_1).first()
        doc2 = db.query(Document).filter(Document.id == doc_id_2).first()

        if not doc1:
            raise ValueError(f"Document 1 with ID '{doc_id_1}' was not found.")
        if not doc2:
            raise ValueError(f"Document 2 with ID '{doc_id_2}' was not found.")

        # Retrieve relevant passages for comparison separately for each document
        compare_queries = [
            "research objective problem methodology approach",
            "model algorithm architecture dataset benchmark data",
            "results performance evaluation strengths limitations",
        ]

        def get_top_passages(doc_id: str) -> List[Dict[str, Any]]:
            collected: Dict[str, Dict[str, Any]] = {}
            for q in compare_queries:
                q_vec = embedding_service.embed_query(q)
                matches = vector_store.search(q_vec, top_k=3, document_ids=[doc_id])
                for m in matches:
                    collected[m["chunk_id"]] = m
            # If search returned fewer than 2 (e.g. if small doc), fallback to DB chunks
            if len(collected) < 2:
                chunks = (
                    db.query(DocumentChunk)
                    .filter(DocumentChunk.document_id == doc_id)
                    .limit(4)
                    .all()
                )
                for c in chunks:
                    collected[c.id] = {
                        "chunk_id": c.id,
                        "document_id": doc_id,
                        "filename": (doc1 if doc_id == doc_id_1 else doc2).original_filename,
                        "page_number": c.page_number,
                        "text": c.text,
                    }
            return list(collected.values())[:6]

        passages_doc1 = get_top_passages(doc_id_1)
        passages_doc2 = get_top_passages(doc_id_2)

        p1_text = "\n\n".join(
            [f"[Page {p['page_number']}]\n{p['text']}" for p in passages_doc1]
        )
        p2_text = "\n\n".join(
            [f"[Page {p['page_number']}]\n{p['text']}" for p in passages_doc2]
        )

        prompt = (
            f"You are comparing two research papers.\n\n"
            f"=== Paper 1: {doc1.original_filename} ===\n{p1_text}\n\n"
            f"=== Paper 2: {doc2.original_filename} ===\n{p2_text}\n\n"
            "Compare both papers strictly across these 7 dimensions in valid JSON:\n"
            "{\n"
            '  "objectives": "Contrast objectives of Paper 1 vs Paper 2",\n'
            '  "methodologies": "Contrast methodologies of Paper 1 vs Paper 2",\n'
            '  "models_and_algorithms": "Contrast models, algorithms, and architectures",\n'
            '  "datasets": "Contrast datasets or benchmarks used (explicitly note if unavailable in either paper)",\n'
            '  "results": "Contrast quantitative or qualitative findings",\n'
            '  "strengths": "Contrast respective strengths",\n'
            '  "limitations": "Contrast respective limitations or shortcomings"\n'
            "}\n"
            "If information for any dimension is unavailable in either paper, clearly state: 'Information unavailable in [Paper Name]'.\n"
            "Return ONLY the JSON object."
        )

        raw_output = ollama_service.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="You are an objective academic peer reviewer. Return valid JSON only.",
            format="json",
            temperature=0.1,
        )

        parsed_json = extract_json_from_llm_response(raw_output)
        comparison = ComparisonDimensions(
            objectives=parsed_json.get("objectives", "Comparison unavailable."),
            methodologies=parsed_json.get("methodologies", "Comparison unavailable."),
            models_and_algorithms=parsed_json.get("models_and_algorithms", "Comparison unavailable."),
            datasets=parsed_json.get("datasets", "Datasets comparison unavailable."),
            results=parsed_json.get("results", "Results comparison unavailable."),
            strengths=parsed_json.get("strengths", "Strengths comparison unavailable."),
            limitations=parsed_json.get("limitations", "Limitations comparison unavailable."),
        )

        citations_1 = [
            SourceCitation(
                document_id=doc1.id,
                filename=doc1.original_filename,
                page_number=p["page_number"],
                chunk_id=p["chunk_id"],
                excerpt=p["text"][:250] + ("..." if len(p["text"]) > 250 else ""),
            )
            for p in passages_doc1[:3]
        ]

        citations_2 = [
            SourceCitation(
                document_id=doc2.id,
                filename=doc2.original_filename,
                page_number=p["page_number"],
                chunk_id=p["chunk_id"],
                excerpt=p["text"][:250] + ("..." if len(p["text"]) > 250 else ""),
            )
            for p in passages_doc2[:3]
        ]

        return CompareResponse(
            document_1=DocumentMetadataBrief(
                id=doc1.id,
                filename=doc1.original_filename,
                page_count=doc1.page_count,
            ),
            document_2=DocumentMetadataBrief(
                id=doc2.id,
                filename=doc2.original_filename,
                page_count=doc2.page_count,
            ),
            comparison=comparison,
            citations_doc_1=citations_1,
            citations_doc_2=citations_2,
        )

    def _normalize_quiz_response(self, raw: Any) -> List[Dict[str, Any]]:
        """Normalize supported LLM quiz response shapes into question dictionaries.

        Supported:
        - A list of question dictionaries.
        - {"questions": [question, ...]}.
        - {"questions": question_dict}.
        - A single question dictionary.

        The options array is never treated as a list of questions.
        """
        def is_question(value: Any) -> bool:
            if not isinstance(value, dict):
                return False
            required = {"question", "options", "correct_answer", "explanation"}
            options = value.get("options")
            return (
                required.issubset(value.keys())
                and isinstance(value.get("question"), str)
                and bool(value["question"].strip())
                and isinstance(options, list)
                and len(options) == 4
                and all(isinstance(option, (str, int, float)) and str(option).strip() for option in options)
                and isinstance(value.get("correct_answer"), (str, int, float))
                and bool(str(value["correct_answer"]).strip())
                and isinstance(value.get("explanation"), str)
                and bool(value["explanation"].strip())
            )

        if isinstance(raw, list):
            candidates = raw
        elif isinstance(raw, dict) and "questions" in raw:
            inner = raw["questions"]
            candidates = inner if isinstance(inner, list) else [inner] if isinstance(inner, dict) else []
        elif is_question(raw):
            candidates = [raw]
        else:
            candidates = []

        valid = [candidate for candidate in candidates if is_question(candidate)]
        if not valid:
            raise ValueError("LLM response did not contain a valid question or questions array.")
        return valid

    def generate_quiz(
        self,
        document_ids: List[str],
        num_questions: int = 5,
        difficulty: str = "Medium",
        db: Session = None,
    ) -> QuizResponse:
        """Generate distinct MCQs, grounding each citation in its source chunk.

        A separate, rotating passage is supplied for each question. This reduces
        repetition from small local models and lets the backend attach verified
        page metadata without trusting metadata invented by the LLM.
        """
        if not document_ids:
            raise ValueError("Select at least one document.")
        if not isinstance(num_questions, int) or not 1 <= num_questions <= 10:
            raise ValueError("Question count must be between 1 and 10.")

        docs = db.query(Document).filter(Document.id.in_(document_ids)).all()
        if not docs:
            raise ValueError("None of the specified document IDs were found.")

        doc_names = {doc.id: doc.original_filename for doc in docs}
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id.in_(document_ids))
            .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
            .all()
        )
        if not chunks:
            raise ValueError("No text passages found in selected documents.")

        # Use a bounded set of distinct source passages. Each requested question
        # starts at a different passage; retries move to another passage.
        generated: List[QuizQuestionItem] = []
        seen_questions = set()
        max_attempts_per_question = 3

        for question_index in range(num_questions):
            accepted = None
            last_error = "No candidate was accepted."
            previous_questions = "\n".join(
                f"- {item.question}" for item in generated
            ) or "(none)"

            for attempt in range(max_attempts_per_question):
                focus_index = (question_index * max_attempts_per_question + attempt) % len(chunks)
                source_chunk = chunks[focus_index]
                source_doc_id = str(source_chunk.document_id)
                source_filename = doc_names.get(source_chunk.document_id, "Unknown document")
                source_page = int(source_chunk.page_number)

                passage = (
                    f"[DocID: {source_doc_id} | Document: '{source_filename}' | "
                    f"Page: {source_page}]\n{source_chunk.text}"
                )
                prompt = (
                    "Create exactly ONE distinct multiple-choice question based only on the research passage below.\n"
                    f"Difficulty: {difficulty}. Requested question {question_index + 1} of {num_questions}.\n\n"
                    f"SOURCE PASSAGE:\n{passage}\n\n"
                    f"Previously generated questions (do not repeat or test the same fact):\n{previous_questions}\n\n"
                    "Return one JSON object with exactly these fields: question, options, correct_answer, explanation. "
                    "The options field must be an array of exactly four distinct strings. "
                    "correct_answer may be the exact option text or its A/B/C/D label. "
                    "The question must test a specific fact or concept in this passage, not a generic question. "
                    "Do not include document IDs, filenames, page numbers, or citations; the application attaches "
                    "verified source metadata. Return valid JSON only."
                )

                try:
                    raw_output = ollama_service.chat(
                        messages=[{"role": "user", "content": prompt}],
                        system_prompt=(
                            "You create accurate, evidence-grounded academic assessment questions. "
                            "Return exactly one valid JSON object. Do not return an array or wrapper."
                        ),
                        format="json",
                        temperature=0.2,
                    )
                    parsed = extract_json_from_llm_response(raw_output)
                    candidates = self._normalize_quiz_response(parsed)
                    if len(candidates) != 1:
                        last_error = f"Expected one question, received {len(candidates)}."
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue

                    candidate = candidates[0]
                    question_text = candidate["question"].strip()
                    # Correct regex: collapse punctuation/whitespace for stable duplicate detection.
                    fingerprint = re.sub(r"\W+", " ", question_text.casefold()).strip()
                    if not fingerprint:
                        last_error = "Question text was empty after normalization."
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue
                    if fingerprint in seen_questions:
                        last_error = "The model repeated a previously generated question."
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue

                    options = [str(option).strip() for option in candidate["options"]]
                    if len(options) != 4 or any(not option for option in options):
                        last_error = f"Expected four non-empty options, received {len(options)}."
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue
                    normalized_options = [option.casefold() for option in options]
                    if len(set(normalized_options)) != 4:
                        last_error = "The response contained duplicate answer options."
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue

                    try:
                        correct_answer = self._resolve_correct_answer(candidate["correct_answer"], options)
                    except ValueError as exc:
                        last_error = str(exc)
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue

                    explanation = str(candidate.get("explanation", "")).strip()
                    if not explanation:
                        last_error = "The response did not include an explanation."
                        logger.info("Quiz Q%s attempt %s rejected: %s", question_index + 1, attempt + 1, last_error)
                        continue

                    accepted = QuizQuestionItem(
                        question=question_text,
                        options=options,
                        correct_answer=correct_answer,
                        explanation=explanation,
                        document_id=source_doc_id,
                        source_document=source_filename,
                        page_number=source_page,
                    )
                    seen_questions.add(fingerprint)
                    break

                except Exception as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
                    logger.warning(
                        "Quiz question %s attempt %s failed: %s",
                        question_index + 1,
                        attempt + 1,
                        last_error,
                    )

            if accepted is None:
                raise ValueError(
                    f"Could generate only {len(generated)} of {num_questions} requested questions. "
                    f"Question {question_index + 1} failed after {max_attempts_per_question} attempts: {last_error}"
                )

            generated.append(accepted)

        return QuizResponse(
            questions=generated,
            total_questions=len(generated),
            difficulty=difficulty,
            source_document_ids=document_ids,
        )


rag_service = RAGService()
