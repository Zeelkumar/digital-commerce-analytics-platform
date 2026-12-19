# Reproduce the analysis

## Inspect without a cloud account

From the repository root, open `docs/index.html` directly in a browser. It includes aggregate data, including small groups, from a fixed 92-day public sample. Anyone can inspect the embedded values. Never replace it with confidential or production data. The HTML snapshot does not auto-refresh when you rerun BigQuery. The interactive web dashboard and the Power BI visuals are separate implementations.

Use Python 3.11. The snapshot suite uses only the standard library.

```bash
python3 -m unittest discover -s tests -p 'test_public_snapshot.py' -v
```

For local processing on macOS or Linux, create a virtual environment. Dependencies in requirements.txt are unpinned. Record your working versions before changing them.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_pipeline_fixture.py' -v
```

The fixture generates temporary data and exercises the order, product, customer and Power BI workbook scripts. It does not require the private intermediate CSVs. It tests duplicate orders, conflicting revenue, a missing ID, repeat purchases and offsetting line-item differences.

## Rebuild from BigQuery

Use a Google Cloud project with BigQuery query permissions and access to the public dataset. Set up local Application Default Credentials with the Google Cloud CLI. Use your own project ID in a local .env file based on .env.example. Never commit credentials.

```bash
gcloud auth application-default login
cp -n .env.example .env
```

Edit GOOGLE_CLOUD_PROJECT in .env before continuing. The following steps execute queries and can incur processing charges. The extractor estimates bytes and then runs automatically. Its limits are 5 GiB per query and a 20 GiB estimate per stage, not a global spending cap. Run from a clean checkout or back up prior local outputs. Each stage writes to fixed paths. Stop if any command fails.

```bash
PIPELINE_STAGE=exploration python pipelines/extract.py
PIPELINE_STAGE=model python pipelines/extract.py
PIPELINE_STAGE=product python pipelines/extract.py
python pipelines/transform.py
python pipelines/transform_products.py
python pipelines/transform_customers.py
python -m pytest -v
python pipelines/export_excel.py
python pipelines/export_powerbi.py
```

The original seven integration tests need the generated model and exploration CSVs. They will fail on a fresh clone until those data are built. Use the offline checks above for a quick review. Do not use Python optimization mode because it removes the pipeline assertions.

- SQL extracts and manifests are under data/processed/exploration, data/raw/model and data/raw/product.
- Model tables and reconciliation summaries are under data/processed/model.
- Excel report output is reports/digital_commerce_report.xlsx.
- The 11-table Power BI source is data/processed/model/powerbi_semantic_model.xlsx.
- The public repository includes Power BI screenshots and DAX definitions. It does not include the native report, semantic model or an automated HTML builder. Running the exports alone will not rebuild those interfaces.
