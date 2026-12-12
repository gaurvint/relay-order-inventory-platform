FROM python:3.13-slim
WORKDIR /srv/relay
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home relay
COPY --chown=relay:relay app ./app
USER relay
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
