FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MEDICA_HOST=0.0.0.0 PORT=8501
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 medica && mkdir -p /data /app/.clinic-data && chown medica /data /app/.clinic-data
COPY *.py clinic.css clinic.svg ./
COPY portal/ ./portal/
COPY .streamlit/config.toml ./.streamlit/config.toml
USER medica
EXPOSE 8501
CMD ["python","server.py"]
