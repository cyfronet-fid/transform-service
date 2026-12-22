# Most Wiedzy

The pipeline retrieves Open Research Data records from the Most Wiedzy API, transforms them into the EOSC PL schema, and sends them in batches to the Solr collections configured in `.env`.

1. Copy `eosc_pl/.env.template` to `eosc_pl/.env` and provide your API token in `MOST_WIEDZY_API_TOKEN`.

2. Run a test without Solr indexing:

   ```bash
   uv run --with requests --with pandas --with python-dotenv --with pydantic --with pydantic-settings python -m eosc_pl.most_wiedzy.pipeline --limit 10 --dry-run --output eosc_pl/output/most_wiedzy.json
   ```

3. After verifying the output, run the pipeline without `--dry-run` to send records to Solr:

   ```bash
   uv run --with requests --with pandas --with python-dotenv --with pydantic --with pydantic-settings python -m eosc_pl.most_wiedzy.pipeline
   ```

The `--limit` option limits the number of records processed, `--batch-size` specifies the page size, `--output` saves the resulting JSON file, and `--dry-run` skips Solr indexing.

The API URL, timeout, batch size, and Solr collections can all be configured in `.env`.