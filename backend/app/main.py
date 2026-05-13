from fastapi import FastAPI


app = FastAPI(title="ForgeDesk API")


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": app.title}
