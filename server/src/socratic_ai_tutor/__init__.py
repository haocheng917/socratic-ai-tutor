def main() -> None:
    import uvicorn

    from socratic_ai_tutor.main import app

    uvicorn.run(app, host="0.0.0.0", port=8000)
