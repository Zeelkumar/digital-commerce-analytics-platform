import os
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")

STAGE = os.getenv("PIPELINE_STAGE", "exploration")

if STAGE == "model":
    SQL_DIR = ROOT / "sql" / "transformation"
    OUTPUT_DIR = ROOT / "data" / "raw" / "model"
elif STAGE == "product":
    SQL_DIR = ROOT / "sql" / "product"
    OUTPUT_DIR = ROOT / "data" / "raw" / "product"
elif STAGE == "exploration":
    SQL_DIR = ROOT / "sql" / "exploration"
    OUTPUT_DIR = ROOT / "data" / "processed" / "exploration"
else:
    raise ValueError(f"Unsupported pipeline stage: {STAGE}")

MAX_QUERY_BYTES = 5 * 1024**3
MAX_TOTAL_BYTES = 20 * 1024**3

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def main():
    if not PROJECT_ID:
        raise ValueError("GOOGLE_CLOUD_PROJECT is not configured.")

    client = bigquery.Client(project=PROJECT_ID)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    sql_files = sorted(SQL_DIR.glob("*.sql"))

    if not sql_files:
        raise FileNotFoundError("No SQL files found.")

    logging.info("Connected project: %s", PROJECT_ID)

    # Estimate processing volume before executing queries.
    total_estimated_bytes = 0

    for sql_file in sql_files:
        dry_run = client.query(
            sql_file.read_text(),
            location="US",
            job_config=bigquery.QueryJobConfig(
                dry_run=True,
                use_query_cache=False
            )
        )

        estimated_bytes = dry_run.total_bytes_processed
        total_estimated_bytes += estimated_bytes

        logging.info(
            "%s | Estimated: %.2f MiB",
            sql_file.name,
            estimated_bytes / 1024**2
        )

        if estimated_bytes > MAX_QUERY_BYTES:
            raise RuntimeError(
                f"{sql_file.name} exceeds the per-query limit."
            )

    if total_estimated_bytes > MAX_TOTAL_BYTES:
        raise RuntimeError("Total query processing limit exceeded.")

    # Execute approved queries and export results.
    manifest = []

    for sql_file in sql_files:
        logging.info("Executing: %s", sql_file.name)

        job = client.query(
            sql_file.read_text(),
            location="US",
            job_config=bigquery.QueryJobConfig(
                maximum_bytes_billed=MAX_QUERY_BYTES
            )
        )

        df = job.result().to_dataframe(
            create_bqstorage_client=False
        )

        output_file = OUTPUT_DIR / f"{sql_file.stem}.csv"

        df.to_csv(output_file, index=False)

        manifest.append({
            "query": sql_file.name,
            "output": output_file.name,
            "rows": len(df),
            "bytes_processed": job.total_bytes_processed or 0,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

        logging.info(
            "Exported %s rows to %s",
            len(df),
            output_file.name
        )

    manifest_file = OUTPUT_DIR / "run_manifest.json"

    manifest_file.write_text(
        json.dumps(manifest, indent=2)
    )

    logging.info("Extraction pipeline completed successfully.")


if __name__ == "__main__":
    main()
