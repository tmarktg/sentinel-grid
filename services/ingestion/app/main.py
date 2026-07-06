from fastapi import FastAPI

app = FastAPI(title="Sentinel-Grid Ingestion Service")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
