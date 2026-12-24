# Release checklist

The source was approved for GitHub publication on Wednesday, December 23, 2026. The live demo has a separate release process. There is no deployed URL in this package.

## Local service without Docker

1. Use Python 3.12, a dedicated PostgreSQL database and the commands in [verification](verification.md) to install, migrate and seed. Use a direct database connection for migrations.
2. Generate separate random reader and writer keys using `python3 setup_local.py` and load them into the shell with `set -a; . ./.env; set +a`. Never commit the file. For development only, bootstrap a new local database with `python -m app.provision` as owner to provision the restricted role. Switch DATABASE_URL to that role for runtime.
3. Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` from the repository root. Visit the dashboard and /docs.

## Hosted plan after approval

- Start with a dedicated PostgreSQL database, such as Neon. Run the migration and seed commands once with the owner connection. Create a separate login named daymark_runtime with a generated secret and apply the grants in app/provision.py using the database owner. Set a restricted TLS connection string for the web process.
- Use the Dockerfile for a Render web service. Set DATABASE_URL, READER_KEY and WRITER_KEY as private runtime variables. Each key must be distinct, randomly generated and at least 24 characters. The dashboard intentionally returns the reader key to every visitor. Keep the writer private. Configure /health as the readiness check. Check current hosting costs and quotas before activation. An idle service may take time to wake.
- Apply edge rate and body limits, restrict writer access and avoid logging headers or input bodies. Schedule authenticated POST /reminders/due once daily if current due statuses are needed. No email or SMS is sent.
- Verify the hosted default branch CI result. Open a signed-out browser and run the README walkthrough. Check a rejected reader write, a replay and the contents of an exported calendar. Import only into a disposable test calendar. Record the actual URL, revision and results before changing release claims.
- Review any résumé, portfolio or profile changes separately. No such changes are included here.
