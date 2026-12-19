import json
from datetime import date
from core.db import db_session

EXP_BANDS = {
    "0-2": {
        "label": "0–2 Years (Foundations & Execution)",
        "focus": "Clean Python & SQL syntax, CTEs/window functions, ETL/ELT basics, APIs, chunking, embeddings, and basic RAG.",
        "depth": "Focus on correctness, clean code, edge cases (NULLs, duplicates, empty inputs), and clear fundamentals.",
    },
    "2-4": {
        "label": "2–4 Years (Production Scale & Optimization)",
        "focus": "SQL query plans & skew, Spark shuffle/broadcast joins, CDC/SCD Type 2, dbt/Airflow, Hybrid RAG + Reranking, RAGAS evals.",
        "depth": "Probe time/space complexity, partition pruning, Spark memory tuning, retrieval precision/recall, and latency/cost trade-offs.",
    },
    "4-6": {
        "label": "4–6 Years (Senior / Staff Architecture & Trade-Offs)",
        "focus": "Multi-region Lakehouse (Iceberg/Delta), Kafka/Flink exactly-once streaming, LLM Gateway, FinOps, multi-agent systems, 2 AM incident debugging.",
        "depth": "Expect architecture trade-offs, failure modes, SLA math, FinOps cost estimation, and cross-system bottleneck diagnosis.",
    },
}

COMPANY_TRACKS = [
    {"id": "MAANG", "name": "MAANG / Big Tech", "focus": "Complex SQL sessionization, Python algorithmic ETL, TB-scale Spark/Warehouse modeling, system design SLAs."},
    {"id": "Lakehouse", "name": "Databricks / Snowflake", "focus": "Delta/Iceberg internals, Catalyst/AQE, micro-partitions, clustering keys, streaming watermarks, FinOps."},
    {"id": "AILabs", "name": "AI Labs (OpenAI / Anthropic / Perplexity)", "focus": "Hybrid RAG, reranking, structured outputs, agentic reliability, eval harnesses, KV-cache & token latency math."},
    {"id": "Fintech", "name": "Fintech / High-Scale SaaS", "focus": "Exactly-once CDC pipelines, idempotency, SCD Type 2 auditability, PII/guardrails, low-latency inference."},
]

SEED_QUESTIONS = [
    # --- SQL ---
    {
        "slug": "sql-rolling-7d-active",
        "domain": "SQL",
        "exp_band": "0-2",
        "company_tag": "Meta / MAANG",
        "q_type": "Query",
        "title": "Top 2 Highest-Paid Employees Per Department",
        "prompt": "Using the `employees(emp_id, name, dept, salary)` table, write a SQL query to return the top 2 highest-paid employees in each department (include ties if salaries are equal). Return `dept, name, salary, rnk`.",
        "hints": ["Use `DENSE_RANK()` instead of `ROW_NUMBER()` so ties are preserved.", "Partition by `dept` and order by `salary DESC` inside a CTE."],
        "solution": "WITH ranked AS (\n  SELECT dept, name, salary,\n         DENSE_RANK() OVER (PARTITION BY dept ORDER BY salary DESC) AS rnk\n  FROM employees\n)\nSELECT dept, name, salary, rnk\nFROM ranked\nWHERE rnk <= 2\nORDER BY dept, rnk;",
        "followup_traps": "Interviewer trap: What is the difference between `ROW_NUMBER()`, `RANK()`, and `DENSE_RANK()`? What if `salary` has NULLs (`NULLS LAST`)?",
        "starter_code": "WITH ranked AS (\n  SELECT dept, name, salary,\n         DENSE_RANK() OVER (PARTITION BY dept ORDER BY salary DESC) AS rnk\n  FROM employees\n)\nSELECT dept, name, salary, rnk FROM ranked WHERE rnk <= 2;",
    },
    {
        "slug": "sql-user-retention-d1",
        "domain": "SQL",
        "exp_band": "2-4",
        "company_tag": "Amazon / MAANG",
        "q_type": "Query",
        "title": "Day-1 User Retention & Conversion Funnel",
        "prompt": "Using `users(user_id, signup_date, country)` and `events(event_id, user_id, event_name, event_ts)`, compute each user's signup date and whether they had at least one `purchase` event within 24 hours of signup.",
        "hints": ["Left join `users` to `events` filtered on `event_name = 'purchase'`.", "Use `julianday(e.event_ts) - julianday(u.signup_date) BETWEEN 0 AND 1` in SQLite."],
        "solution": "SELECT u.user_id, u.signup_date,\n       MAX(CASE WHEN e.event_id IS NOT NULL THEN 1 ELSE 0 END) AS converted_24h\nFROM users u\nLEFT JOIN events e\n  ON u.user_id = e.user_id\n AND e.event_name = 'purchase'\n AND julianday(e.event_ts) BETWEEN julianday(u.signup_date) AND julianday(u.signup_date) + 1.0\nGROUP BY u.user_id, u.signup_date;",
        "followup_traps": "At 2–4 yrs: Why put the `event_name = 'purchase'` filter inside the `ON` clause instead of `WHERE`? How would you partition `events` in BigQuery/Snowflake to avoid a full table scan?",
        "starter_code": "SELECT u.user_id, u.signup_date,\n       MAX(CASE WHEN e.event_id IS NOT NULL THEN 1 ELSE 0 END) AS converted_24h\nFROM users u\nLEFT JOIN events e ON u.user_id = e.user_id AND e.event_name = 'purchase'\nGROUP BY u.user_id, u.signup_date;",
    },
    {
        "slug": "sql-rag-p95-latency-spike",
        "domain": "SQL",
        "exp_band": "4-6",
        "company_tag": "AI Labs / Perplexity",
        "q_type": "Query",
        "title": "Detect Anomalous RAG Latency & Token Cost Spikes by Model",
        "prompt": "Using `rag_queries(query_id, model, latency_ms, tokens_used, retrieval_hits, created_date)`, write a SQL query to show each model's average latency, total tokens, and flag days where daily avg latency exceeded the model's overall average by >25%.",
        "hints": ["Compute daily metrics in a CTE, then use `AVG(daily_avg) OVER (PARTITION BY model)`.", "Compare `daily_avg > 1.25 * overall_avg`."],
        "solution": "WITH daily AS (\n  SELECT model, created_date,\n         AVG(latency_ms) AS daily_avg_ms,\n         SUM(tokens_used) AS daily_tokens\n  FROM rag_queries\n  GROUP BY model, created_date\n),\nwith_base AS (\n  SELECT *, AVG(daily_avg_ms) OVER (PARTITION BY model) AS model_baseline_ms\n  FROM daily\n)\nSELECT model, created_date, ROUND(daily_avg_ms, 1) AS daily_avg_ms,\n       ROUND(model_baseline_ms, 1) AS baseline_ms, daily_tokens,\n       CASE WHEN daily_avg_ms > 1.25 * model_baseline_ms THEN 'SPIKE' ELSE 'OK' END AS status\nFROM with_base\nORDER BY created_date DESC, model;",
        "followup_traps": "At 4–6 yrs: Why is `AVG()` misleading for latency SLAs compared to `p95`/`p99`? How do you compute approximate percentiles efficiently in Snowflake/DuckDB (`APPROX_QUANTILE`)?",
        "starter_code": "WITH daily AS (\n  SELECT model, created_date, AVG(latency_ms) AS daily_avg_ms, SUM(tokens_used) AS daily_tokens\n  FROM rag_queries GROUP BY model, created_date\n)\nSELECT * FROM daily;",
    },
    # --- PYTHON ---
    {
        "slug": "py-dedupe-events-preserve-order",
        "domain": "Python",
        "exp_band": "0-2",
        "company_tag": "Amazon / MAANG",
        "q_type": "Coding",
        "title": "Deduplicate Streaming Event Records Preserving Latest Timestamp",
        "prompt": "Write a Python function `dedupe_latest(records)` that takes a list of dicts `[{'id': str, 'ts': int, 'val': any}]` and returns a list with only the latest record (highest `ts`) per `id`, sorted by `id`.",
        "hints": ["Use a dict keyed by `id`, updating only when `r['ts'] > best[id]['ts']`.", "Complexity should be O(N log K) for K unique IDs."],
        "solution": "def dedupe_latest(records):\n    best = {}\n    for r in records:\n        rid = r['id']\n        if rid not in best or r['ts'] > best[rid]['ts']:\n            best[rid] = r\n    return [best[k] for k in sorted(best)]",
        "followup_traps": "What if the stream doesn't fit in memory (100M events)? Answer: Partition by hash(id) across workers or use RocksDB/Spark `dropDuplicates` with watermark.",
        "starter_code": "def dedupe_latest(records):\n    # Return list of dicts with highest ts per id, sorted by id\n    pass\n",
        "test_cases": [
            {"call": "dedupe_latest([{'id':'a','ts':1,'val':10},{'id':'a','ts':3,'val':30},{'id':'b','ts':2,'val':20}])", "expected": [{"id": "a", "ts": 3, "val": 30}, {"id": "b", "ts": 2, "val": 20}]},
            {"call": "dedupe_latest([])", "expected": []},
        ],
    },
    {
        "slug": "py-token-chunker-overlap",
        "domain": "Python",
        "exp_band": "2-4",
        "company_tag": "OpenAI / AI Labs",
        "q_type": "Coding",
        "title": "Sliding-Window Word Chunker with Overlap for RAG Pipelines",
        "prompt": "Write `chunk_text(text, max_words=5, overlap=2)` that splits whitespace-delimited words into overlapping chunks. Validate `overlap < max_words` (raise `ValueError` otherwise). Return a list of chunk strings.",
        "hints": ["Step size is `max_words - overlap`.", "Stop as soon as `end >= len(words)` to avoid redundant trailing micro-chunks."],
        "solution": "def chunk_text(text, max_words=5, overlap=2):\n    if overlap >= max_words or max_words <= 0 or overlap < 0:\n        raise ValueError('Invalid chunk parameters')\n    words = text.split()\n    if not words:\n        return []\n    chunks = []\n    step = max_words - overlap\n    for i in range(0, len(words), step):\n        chunks.append(' '.join(words[i:i + max_words]))\n        if i + max_words >= len(words):\n            break\n    return chunks",
        "followup_traps": "At 2–4 yrs: Why is naive word/token chunking bad for markdown tables and legal clauses? Discuss semantic/structure-aware chunking and parent-child retrieval.",
        "starter_code": "def chunk_text(text, max_words=5, overlap=2):\n    # Split text into overlapping word chunks\n    pass\n",
        "test_cases": [
            {"call": "chunk_text('a b c d e f g', 4, 1)", "expected": ["a b c d", "d e f g"]},
            {"call": "chunk_text('', 4, 1)", "expected": []},
        ],
    },
    {
        "slug": "py-rate-limiter-sliding-window",
        "domain": "Python",
        "exp_band": "4-6",
        "company_tag": "Uber / Fintech",
        "q_type": "Coding",
        "title": "Thread-Safe Token/Sliding-Window Rate Limiter for LLM Gateway",
        "prompt": "Implement `SlidingWindowLimiter(limit, window_sec)` with method `allow(user_id, now_ts)` returning `True` if the user has made fewer than `limit` requests in `(now_ts - window_sec, now_ts]`, else `False`.",
        "hints": ["Use `collections.deque` per `user_id` and popleft timestamps `<= now_ts - window_sec`.", "O(1) amortized per call."],
        "solution": "from collections import defaultdict, deque\n\nclass SlidingWindowLimiter:\n    def __init__(self, limit, window_sec):\n        self.limit = limit\n        self.window_sec = window_sec\n        self.hits = defaultdict(deque)\n\n    def allow(self, user_id, now_ts):\n        q = self.hits[user_id]\n        cutoff = now_ts - self.window_sec\n        while q and q[0] <= cutoff:\n            q.popleft()\n        if len(q) >= self.limit:\n            return False\n        q.append(now_ts)\n        return True",
        "followup_traps": "At 4–6 yrs: How do you scale this across 20 stateless API pods? (Redis Lua script with `ZREMRANGEBYSCORE` + `ZCARD` for atomic distributed rate limiting, plus token-based TPM limiting for LLMs).",
        "starter_code": "from collections import defaultdict, deque\n\nclass SlidingWindowLimiter:\n    def __init__(self, limit, window_sec):\n        pass\n    def allow(self, user_id, now_ts):\n        pass\n",
        "test_cases": [
            {"call": "(lambda l: [l.allow('u1', 1), l.allow('u1', 2), l.allow('u1', 3), l.allow('u1', 12)])(SlidingWindowLimiter(2, 10))", "expected": [True, True, False, True]},
        ],
    },
    # --- DATA ENGINEERING ---
    {
        "slug": "de-etl-vs-elt",
        "domain": "Data Engineering",
        "exp_band": "0-2",
        "company_tag": "Snowflake / SaaS",
        "q_type": "Concept Deep-Dive",
        "title": "ETL vs ELT & Why Cloud Warehouses Shifted to ELT",
        "prompt": "Explain ETL vs ELT, when you would still choose ETL (e.g., PII masking before landing), and how Parquet/columnar storage speeds up analytical queries.",
        "hints": ["Compare compute location (external staging server vs cloud warehouse MPP).", "Mention PII/GDPR compliance as a classic reason for pre-load transformation."],
        "solution": "ELT loads raw data into cloud object storage/warehouse first and transforms via SQL/dbt using elastic MPP compute. ETL transforms before loading—still required when stripping PII/PCI fields before warehouse ingestion or reducing massive raw telemetry volumes.",
        "followup_traps": "Why is Parquet 10x faster than CSV for `SELECT SUM(amount) FROM orders`? Column pruning + dictionary/RLE encoding + min/max row-group statistics.",
    },
    {
        "slug": "de-spark-skew-99",
        "domain": "Data Engineering",
        "exp_band": "2-4",
        "company_tag": "Databricks / Uber",
        "q_type": "Production Debugging",
        "title": "Spark Job Stuck at 99% (199/200 Tasks Complete)",
        "prompt": "Your PySpark join between `clicks` (2 TB) and `campaigns` (50 MB) finishes 199 tasks in 2 minutes, while the last task runs for 2 hours and OOMs. Diagnose and fix it.",
        "hints": ["50 MB fits in driver/executor memory -> Broadcast Hash Join!", "If both tables are huge, mention salting skewed keys (e.g., `NULL` or bot `user_id`) and Spark 3 AQE skew join."],
        "solution": "1. Root cause: Data skew on a hot join key (e.g., `user_id IS NULL` or bot traffic) sending millions of rows to 1 reducer.\n2. Immediate fix (50 MB table): Use `broadcast(campaigns)` to eliminate the shuffle completely.\n3. If both tables are large: Enable Spark 3 AQE (`spark.sql.adaptive.skewJoin.enabled=true`), filter/separate NULL keys before join, or apply key salting (0..N).",
        "followup_traps": "What happens if `campaigns` grows to 2 GB and you force `broadcast()`? Driver/Executor OOM! Know `spark.sql.autoBroadcastJoinThreshold` (default 10 MB).",
    },
    {
        "slug": "de-iceberg-vs-delta-streaming",
        "domain": "Data Engineering",
        "exp_band": "4-6",
        "company_tag": "Databricks / Netflix",
        "q_type": "Architecture",
        "title": "Exactly-Once Streaming CDC to Lakehouse (Kafka -> Flink/Spark -> Iceberg)",
        "prompt": "Design an end-to-end CDC pipeline from Postgres to an Apache Iceberg/Delta Lakehouse supporting late-arriving events (up to 2 hours) and GDPR row-level deletes with <5 min freshness.",
        "hints": ["Debezium outbox/WAL -> Kafka -> Flink/Spark Structured Streaming with Watermarks + Checkpointing.", "Discuss Iceberg Copy-on-Write vs Merge-on-Read for frequent GDPR deletes."],
        "solution": "1. Capture: Debezium reads Postgres WAL (at-least-once) -> Kafka partitioned by primary key.\n2. Stream Compute: Flink/Spark Structured Streaming with event-time watermark (2h) + S3 checkpointing + idempotent MERGE INTO.\n3. Storage: Iceberg Merge-on-Read (equality/position delete files) for fast 5-min commits + async compaction jobs to rewrite Parquet files and expire old snapshots.",
        "followup_traps": "What is the small-files problem in 1-minute micro-batches and how do you solve it without hurting read latency? Async bin-packing compaction + Z-Order/Liquid Clustering.",
    },
    # --- GENAI & LLMs ---
    {
        "slug": "genai-rag-chunking-embeddings",
        "domain": "GenAI",
        "exp_band": "0-2",
        "company_tag": "AI Startups",
        "q_type": "Concept Deep-Dive",
        "title": "RAG Pipeline Basics: Chunking, Embeddings & Cosine Similarity",
        "prompt": "Walk through how a Retrieval-Augmented Generation (RAG) pipeline works end-to-end, why overlap matters when chunking, and why cosine similarity is preferred over Euclidean distance for text embeddings.",
        "hints": ["Ingestion (parse -> chunk -> embed -> vector index) + Query (embed -> top-k -> prompt -> cite).", "Cosine measures angle (direction/meaning) invariant to document length."],
        "solution": "RAG splits documents into overlapping chunks (preserving boundary context), embeds them into dense vectors, indexes them (HNSW/IVF), retrieves top-K chunks via cosine similarity (length-normalized dot product), and grounds the LLM prompt with retrieved citations.",
        "followup_traps": "What happens when the user asks 'Summarize the entire 200-page PDF'? Naive top-K RAG fails—need map-reduce / hierarchical summarization.",
    },
    {
        "slug": "genai-hybrid-rag-reranking-evals",
        "domain": "GenAI",
        "exp_band": "2-4",
        "company_tag": "Anthropic / Perplexity",
        "q_type": "Concept Deep-Dive",
        "title": "Why Dense Vector Search Fails on Exact IDs & How Hybrid + Reranking Fixes It",
        "prompt": "Your enterprise RAG misses exact error codes like `ERR_409_CONFLICT` or `Section 173(1)`. Explain why, how Hybrid Search (BM25 + Dense + RRF) + Cross-Encoder Reranking fixes it, and how you measure improvement with RAGAS.",
        "hints": ["Dense embeddings smooth over rare tokens/alphanumeric codes; BM25 gives exact lexical match.", "Bi-encoder (fast recall) -> Cross-encoder reranker (high precision) -> RAGAS (Context Precision, Context Recall, Faithfulness)."],
        "solution": "1. Problem: Bi-encoder embeddings compress meaning into fixed vectors and lose exact token matching on IDs/acronyms.\n2. Fix: Retrieve top-50 from BM25 + top-50 from Dense Vector DB, fuse via Reciprocal Rank Fusion (RRF), and pass top-20 to a Cross-Encoder reranker (e.g., Cohere/BGE-reranker) to pick top-5.\n3. Eval: Track Context Recall & Precision (retrieval) and Faithfulness & Answer Relevance (generation) on a golden 100-query eval set.",
        "followup_traps": "At 2–4 yrs: What is the latency penalty of a Cross-Encoder on 50 docs vs 15 docs? (~150–400ms; batch/truncate carefully).",
    },
    {
        "slug": "genai-llm-gateway-finops-debug",
        "domain": "GenAI",
        "exp_band": "4-6",
        "company_tag": "OpenAI / Scale AI",
        "q_type": "Production Debugging",
        "title": "LLM App Monthly Bill Doubled & p99 Latency Hit 14s — Debug & Architect Fix",
        "prompt": "Your production RAG + Agent service saw monthly LLM costs jump from $12k to $28k and p99 latency spike to 14s after launching multi-step tool use. Diagnose and re-architect it.",
        "hints": ["Check prompt bloat (unbounded chat history / huge chunks), agent loop retries, missing semantic cache, and model routing (using Pro/Opus for simple classification).", "Calculate input vs output token cost asymmetry."],
        "solution": "1. Root Causes: Multi-turn agent loops re-sending 15k+ context tokens per hop; no semantic cache; Frontier model used for intent routing.\n2. Fixes: (a) Model routing (Flash/Haiku for intent/classification, Pro only for synthesis); (b) Cap/summarize history + compress retrieved chunks; (c) Semantic/exact prompt cache (Redis); (d) Prompt caching for static system instructions; (e) Hard max_steps=4 circuit breaker + streaming TTFT.",
        "followup_traps": "At 4–6 yrs: Why do output tokens cost 3–5x more than input tokens? Autoregressive sequential decoding is memory-bandwidth bound (KV-cache reads per token) vs parallel prefill.",
    },
]

CONCEPT_GUIDES = [
    {
        "id": "spark-aqe-skew",
        "domain": "Data Engineering",
        "exp_band": "2-4",
        "title": "Spark Internals: Shuffle, Broadcast Join & Skew Mitigation",
        "summary": "Why wide transformations trigger disk/network shuffles and how AQE + Broadcast Joins eliminate 90% of Spark bottlenecks.",
        "key_points": [
            "Narrow (map, filter) = no data movement; Wide (groupBy, join, repartition) = Shuffle across executors.",
            "Broadcast Hash Join (`broadcast(small_df)`) sends the small table (<10–100 MB) to all executors—zero shuffle on the large table.",
            "AQE (`spark.sql.adaptive.enabled=true`) dynamically coalesces shuffle partitions and splits skewed partitions at runtime.",
        ],
        "why_not_x": "Why not just use `repartition(1000)` everywhere? Over-partitioning creates thousands of tiny tasks & small output files, spiking driver scheduling overhead and S3 LIST costs.",
    },
    {
        "id": "iceberg-vs-delta",
        "domain": "Data Engineering",
        "exp_band": "4-6",
        "title": "Lakehouse Formats: Apache Iceberg vs Delta Lake Internals",
        "summary": "How metadata layers bring ACID transactions, time travel, and schema evolution to S3/ADLS Parquet lakes.",
        "key_points": [
            "Iceberg uses a 3-tier metadata tree (Catalog -> Metadata JSON -> Manifest List -> Manifest Files -> Parquet) enabling engine-agnostic hidden partitioning.",
            "Delta Lake uses an ordered `_delta_log/*.json` + Parquet checkpoints with Z-Ordering / Liquid Clustering.",
            "Copy-on-Write (fast reads, slower updates) vs Merge-on-Read (fast streaming deletes/updates, needs async compaction).",
        ],
        "why_not_x": "Why Iceberg/Delta over raw Hive-partitioned Parquet? Raw Hive requires expensive S3 `LIST` operations, lacks atomic multi-file commits, and corrupts readers during failed writes.",
    },
    {
        "id": "hybrid-rag-rerank",
        "domain": "GenAI",
        "exp_band": "2-4",
        "title": "Production RAG: Hybrid Search (BM25 + Dense) & Reranking",
        "summary": "The standard 2-stage retrieval architecture used by top AI teams to fix recall and precision.",
        "key_points": [
            "Stage 1 (Recall): Run BM25 (exact keywords/IDs) + Dense HNSW (semantic) in parallel -> fuse with Reciprocal Rank Fusion (RRF).",
            "Stage 2 (Precision): Cross-Encoder reranker scores (query, chunk) pairs jointly to pick top 5–8 chunks.",
            "Evaluate retrieval separately from generation using Context Recall, Context Precision, and Faithfulness (RAGAS).",
        ],
        "why_not_x": "Why not put all 50 retrieved chunks into a 1M-context LLM? 'Lost in the Middle' attention degradation, 5x higher token cost, and slower Time-To-First-Token (TTFT).",
    },
    {
        "id": "rag-vs-finetune",
        "domain": "GenAI",
        "exp_band": "4-6",
        "title": "RAG vs Fine-Tuning (LoRA/DPO) vs Context Engineering",
        "summary": "How Staff AI Engineers decide between prompting, RAG, and fine-tuning.",
        "key_points": [
            "Use RAG when knowledge changes frequently, requires citations, or needs per-user access control (RBAC).",
            "Use Fine-Tuning (SFT/LoRA) to teach strict output format, domain tone, tool-calling syntax, or compress long few-shot prompts.",
            "Use DPO/RLHF to align preferences (e.g., refusal boundaries, conciseness).",
        ],
        "why_not_x": "Why NOT fine-tune for new company facts? Fine-tuning is expensive to refresh daily, cannot enforce document-level ACLs, and still hallucinates facts without retrieval grounding.",
    },
]

DESIGN_SCENARIOS = [
    {
        "slug": "design-enterprise-rag-lakehouse",
        "exp_band": "4-6",
        "title": "Enterprise Multi-Tenant RAG + Real-Time Analytics Platform",
        "prompt": "Design a platform ingesting 50M documents/day (PDFs, Slack, Confluence) with <5 min freshness, strict tenant RBAC, and <2s p95 query latency.",
        "focus": "Ingestion (Kafka/workers), Incremental Chunking/Dedup, Hybrid Vector+BM25 with tenant metadata filters, Semantic Cache, RAGAS Evals, FinOps cost math.",
    },
    {
        "slug": "debug-spark-oom-2am",
        "exp_band": "2-4",
        "title": "2 AM Incident: Daily PySpark Aggregation OOM & SLA Breach",
        "prompt": "Your nightly 10 TB PySpark pipeline ran in 25 mins for 6 months. Tonight it crashed with `Container killed by YARN for exceeding memory limits` after 3 hours. Walk through your triage & fix.",
        "focus": "Spark UI (Stages, Spill, GC time, Skewed Task), `collect()`/`toPandas()` traps, Broadcast OOM, AQE skew join, executor memoryOverhead.",
    },
    {
        "slug": "design-cdc-feature-store",
        "exp_band": "4-6",
        "title": "Real-Time Fraud Feature Store & Lakehouse (Fintech)",
        "prompt": "Design a streaming pipeline computing 5-min and 24-hr rolling transaction aggregates from Postgres/Kafka for both online ML inference (<20ms) and offline training (point-in-time correct).",
        "focus": "Debezium CDC, Flink stateful windowing + RocksDB, Redis online store + Iceberg offline store, point-in-time join (no data leakage).",
    },
]


def seed_rishi_data():
    """Idempotently seed Rishi's curated questions and initial flashcards."""
    today_iso = date.today().isoformat()
    with db_session() as conn:
        for q in SEED_QUESTIONS:
            conn.execute(
                """INSERT OR IGNORE INTO rishi_questions
                   (slug, domain, exp_band, company_tag, q_type, title, prompt, hints_json, solution, followup_traps, starter_code, test_cases_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    q["slug"], q["domain"], q["exp_band"], q["company_tag"], q["q_type"],
                    q["title"], q["prompt"], json.dumps(q.get("hints", [])), q["solution"],
                    q.get("followup_traps", ""), q.get("starter_code", ""), json.dumps(q.get("test_cases", [])),
                ),
            )

        fc_count = conn.execute("SELECT COUNT(*) FROM rishi_flashcards").fetchone()[0]
        if fc_count == 0:
            starter_cards = [
                ("SQL", "0-2", "Difference between ROW_NUMBER(), RANK(), and DENSE_RANK()?", "ROW_NUMBER: 1,2,3,4 (unique). RANK: 1,2,2,4 (gaps on ties). DENSE_RANK: 1,2,2,3 (no gaps on ties).", today_iso),
                ("Data Engineering", "2-4", "When does a Spark Broadcast Hash Join fail with OOM?", "When the broadcasted table exceeds driver/executor memory (or `autoBroadcastJoinThreshold` is forced too high on a growing dimension table).", today_iso),
                ("GenAI", "2-4", "Why use Hybrid Search (BM25 + Dense) instead of pure Vector Search?", "Dense vectors miss exact IDs, error codes, and rare acronyms; BM25 captures exact lexical matches and RRF fuses both.", today_iso),
                ("GenAI", "4-6", "Why do LLM output tokens cost 3–5x more than input tokens?", "Input prefill is parallelizable (compute-bound), whereas output generation is sequential autoregressive decoding (memory-bandwidth bound on KV cache).", today_iso),
            ]
            conn.executemany(
                "INSERT INTO rishi_flashcards (domain, exp_band, front, back, next_review_date) VALUES (?, ?, ?, ?, ?)",
                starter_cards,
            )
