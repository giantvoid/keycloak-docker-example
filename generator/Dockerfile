FROM python:3.13.18-slim-bookworm

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY kcgen /app/kcgen

ENV PYTHONPATH=/app
ENV PYTHONDONTWRITEBYTECODE=1

ENTRYPOINT ["python", "-m", "kcgen"]
CMD ["--init", "/config/init.yaml", "--out", "/out"]
