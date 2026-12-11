FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY src /app/src
COPY datasets /app/datasets
USER 10001
ENTRYPOINT ["python", "-m", "drishti"]
CMD ["--file", "datasets/notice.html", "--query", "maintenance schedule"]
