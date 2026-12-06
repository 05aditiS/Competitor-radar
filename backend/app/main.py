from fastapi import FastAPI

app = FastAPI(title="Competitor Radar")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
