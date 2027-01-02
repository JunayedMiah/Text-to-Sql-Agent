FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt


COPY src ./src
COPY app.py ./
RUN pip install --no-cache-dir --no-deps .


RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD [ "uvicorn", "sqlagent.api:app", "--host", "0.0.0.0", "--port", "8000" ]
