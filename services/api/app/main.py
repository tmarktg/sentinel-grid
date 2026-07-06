from fastapi import FastAPI

app = FastAPI(title="Sentinel-Grid API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
