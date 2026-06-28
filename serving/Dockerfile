FROM python:3.11-slim
 
COPY requirements-image.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
 
COPY code/ /opt/program/
RUN chmod +x /opt/program/serve
WORKDIR /opt/program
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/opt/program:${PATH}"
 
RUN python -c "import numpy, scipy, sklearn, pandas, xgboost, feature_engine, statsmodels, imblearn, fastapi, uvicorn; import inference; print('IMPORT OK')"
 
EXPOSE 8080
 