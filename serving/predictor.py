import json

import pandas as pd
from fastapi import FastAPI, Request, Response

from inference import load_model, score

MODEL_PATH = "/opt/ml/model/fraud_model.joblib"

app = FastAPI(title="Fraud Detection")
_model = load_model(MODEL_PATH)


@app.get("/ping")
def ping():
    return Response(status_code=200)


@app.post("/invocations")
async def invocations(request: Request):
    payload = json.loads((await request.body()).decode("utf-8"))
    if isinstance(payload, dict) and "instances" in payload:
        payload = payload["instances"]
    if isinstance(payload, dict):
        payload = [payload]
    result = score(pd.DataFrame(payload), _model)
    return Response(
        content=json.dumps(result.to_dict(orient="records")),
        media_type="application/json",
    )