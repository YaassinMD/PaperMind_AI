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
    """Extract the first complete JSON value from an LLM response."""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("LLM returned an empty response.")

    # Remove a surrounding Markdown code fence, if present.
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\\s*", "", cleaned, count=1, flags=re.IGNORECASE)
        cleaned = re.sub(r"\\s*```$", "", cleaned, count=1)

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



    def _resolve_correct_answer(self, raw_answer: str, options: List[str]) -> str:
        """Map a raw correct answer to one of the provided option strings.

        Acceptable formats:
        - Exact match to an option (case‑insensitive, trimmed).
        - Single letters A‑D (or a‑d) optionally followed by punctuation.
        - Letter with the option text (e.g., "A. Option text").
        """
        answer = raw_answer.strip()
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

    """
    Orchestrates Vector Retrieval, Context Building, and Grounded Ollama LLM Generation.
    """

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
        """
        Hierarchical document summarization for research papers.
        Batches long documents to avoid context blowout and synthesizes structured findings.
        """
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            raise ValueError(f"Document with ID '{document_id}' not found.")

        if doc.status != DocumentStatus.READY.value:
            raise ValueError(
                f"Cannot summarize document '{doc.original_filename}'. Status is '{doc.status}': {doc.error_message or 'No extractable text.'}"
            )

        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
            .all()
        )

        if not chunks:
            raise ValueError("No text chunks found for this document.")

        # Batch chunks (up to 4 chunks per batch ~4,000 characters)
        batch_size = 4
        chunk_batches = [chunks[i : i + batch_size] for i in range(0, len(chunks), batch_size)]

        intermediate_summaries = []
        for b_idx, batch in enumerate(chunk_batches, start=1):
            batch_text = "\n\n".join(
                [f"[Page {c.page_number}]\n{c.text}" for c in batch]
            )
            prompt = (
                f"Analyze this excerpt from research paper '{doc.original_filename}' (Section {b_idx}/{len(chunk_batches)}):\n"
                f"{batch_text}\n\n"
                f"List the key objectives, methodology details, findings, concepts, or limitations mentioned in this section as concise bullet points."
            )
            sub_summary = ollama_service.chat(
                messages=[{"role": "user", "content": prompt}],
                system_prompt="You are an expert research analyst. Extract key factual points faithfully.",
                temperature=0.1,
            )
            intermediate_summaries.append(sub_summary)

        # Final Synthesis
        combined_points = "\n\n".join(
            [f"--- Section {i+1} Notes ---\n{s}" for i, s in enumerate(intermediate_summaries)]
        )

        synthesis_prompt = (
            f"Based on the following extracted notes from the research paper '{doc.original_filename}', "
            f"generate a comprehensive, structured summary in valid JSON format.\n\n"
            f"Notes:\n{combined_points}\n\n"
            f"Your output MUST be a valid JSON object matching this schema exactly:\n"
            "{\n"
            '  "research_objective": "Clear description of the core research problem and objective",\n'
            '  "methodology": "Detailed methodology, datasets, techniques, and architecture used",\n'
            '  "main_findings": ["Key finding 1", "Key finding 2", "Key finding 3"],\n'
            '  "important_concepts": ["Important term/concept 1", "Important term/concept 2"],\n'
            '  "limitations": "Reported limitations, constraints, or caveats (or null if none mentioned)"\n'
            "}\n"
            "Return ONLY the JSON object."
        )

        raw_output = ollama_service.chat(
            messages=[{"role": "user", "content": synthesis_prompt}],
            system_prompt="You are an academic researcher. Respond only with valid JSON.",
            format="json",
            temperature=0.1,
        )

        parsed_json = extract_json_from_llm_response(raw_output)
        summary_content = SummaryContent(
            research_objective=parsed_json.get("research_objective", "Not explicitly stated in document."),
            methodology=parsed_json.get("methodology", "Not specified."),
            main_findings=parsed_json.get("main_findings") or ["No explicit findings extracted."],
            important_concepts=parsed_json.get("important_concepts") or [],
            limitations=parsed_json.get("limitations"),
        )

        # Include sample source citations from the beginning and end of the document
        sample_chunks = [chunks[0]]
        if len(chunks) > 1:
            sample_chunks.append(chunks[-1])

        citations = [
            SourceCitation(
                document_id=doc.id,
                filename=doc.original_filename,
                page_number=c.page_number,
                chunk_id=c.id,
                excerpt=c.text[:250] + ("..." if len(c.text) > 250 else ""),
            )
            for c in sample_chunks
        ]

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
        """Generate exactly the requested number of grounded MCQs.

        Requests one question per LLM call because the local model has repeatedly
        returned a single question object even when asked for an array.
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
            .limit(12)
            .all()
        )
        if not chunks:
            raise ValueError("No text passages found in selected documents.")

        passages_text = "\n\n".join(
            f"[DocID: {chunk.document_id} | Document: '{doc_names.get(chunk.document_id)}' | "
            f"Page: {chunk.page_number}]\n{chunk.text}"
            for chunk in chunks
        )

        generated: List[QuizQuestionItem] = []
        seen_questions = set()
        max_attempts_per_question = 2

        for question_index in range(num_questions):
            previous_questions = "\n".join(
                f"- {item.question}" for item in generated
            ) or "(none)"

            prompt = (
                "Create exactly ONE multiple-choice question based strictly on the supplied research passages.\n"
                f"Target difficulty: {difficulty}. This is question {question_index + 1} of {num_questions}.\n\n"
                f"Research passages:\n{passages_text}\n\n"
                f"Previously generated questions (do not repeat or paraphrase these):\n{previous_questions}\n\n"
                "Return one JSON question object (not an array and not a wrapper object) with exactly these fields: "
                "question, options, correct_answer, explanation, document_id, source_document, page_number. "
                "Options must be exactly four distinct strings. correct_answer must equal one of the four option strings. "
                "Use only a document ID, filename, and page number shown in the supplied passage tags. "
                "Do not invent source metadata. Return JSON only."
            )

            last_error = None
            accepted = None
            for attempt in range(max_attempts_per_question):
                try:
                    raw_output = ollama_service.chat(
                        messages=[{"role": "user", "content": prompt}],
                        system_prompt=(
                            "You create evidence-grounded academic assessment questions. "
                            "Return one valid JSON question object only. Do not return a questions wrapper."
                        ),
                        format="json",
                        temperature=0.2,
                    )
                    parsed = extract_json_from_llm_response(raw_output)
                    candidates = self._normalize_quiz_response(parsed)

                    for candidate in candidates:
                        question_text = candidate["question"].strip()
                        fingerprint = re.sub(r"\\W+", " ", question_text.casefold()).strip()
                        if not fingerprint or fingerprint in seen_questions:
                            continue

                        options = [str(option).strip() for option in candidate["options"]]
                        if len(set(options)) != 4:
                            continue
                        correct_answer = str(candidate["correct_answer"]).strip()
                        if correct_answer not in options:
                            # Resolve answer formats like "A", "B)", "A. Option text", etc.
                            try:
                                correct_answer = self._resolve_correct_answer(candidate["correct_answer"], options)
                            except ValueError as e:
                                logger.debug(f"Correct answer mapping failed: {e}")
                                continue
                        if correct_answer not in options:
                            continue

                        # Resolve citation only against the chunks actually supplied to the LLM.
                        candidate_doc_id = str(candidate.get("document_id") or "")
                        candidate_filename = str(candidate.get("source_document") or "")
                        try:
                            candidate_page = int(candidate.get("page_number"))
                        except (TypeError, ValueError):
                            candidate_page = None

                        matching_chunks = [
                            chunk for chunk in chunks
                            if (not candidate_doc_id or str(chunk.document_id) == candidate_doc_id)
                            and (not candidate_filename or doc_names.get(chunk.document_id) == candidate_filename)
                            and (candidate_page is None or int(chunk.page_number) == candidate_page)
                        ]
                        if not matching_chunks:
                            # If only the LLM's page is wrong/missing, retain a real citation
                            # from the selected documents rather than trusting invented metadata.
                            doc_chunks = [chunk for chunk in chunks if str(chunk.document_id) == candidate_doc_id]
                            matching_chunks = doc_chunks or [chunks[0]]
                        source_chunk = matching_chunks[0]
                        source_doc_id = str(source_chunk.document_id)
                        source_filename = doc_names.get(source_chunk.document_id, docs[0].original_filename)
                        source_page = int(source_chunk.page_number)

                        accepted = QuizQuestionItem(
                            question=question_text,
                            options=options,
                            correct_answer=correct_answer,
                            explanation=candidate["explanation"].strip(),
                            document_id=source_doc_id,
                            source_document=source_filename,
                            page_number=source_page,
                        )
                        seen_questions.add(fingerprint)
                        break

                    if accepted is not None:
                        break
                    last_error = ValueError("The response contained no new, fully valid question.")
                except Exception as exc:
                    last_error = exc
                    logger.warning(
                        "Quiz question %s attempt %s failed: %s",
                        question_index + 1,
                        attempt + 1,
                        exc,
                    )

            if accepted is None:
                raise ValueError(
                    f"Could generate only {len(generated)} of {num_questions} requested questions. "
                    f"Question {question_index + 1} failed: {last_error}"
                )
            generated.append(accepted)

        return QuizResponse(
            questions=generated,
            total_questions=len(generated),
            difficulty=difficulty,
            source_document_ids=document_ids,
        )


rag_service = RAGService()
