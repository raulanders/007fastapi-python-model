from enum import Enum
from typing import List
from fastapi import FastAPI
from pydantic import BaseModel, Field
import joblib
import re

# =========================
# CARGA DEL MODELO
# =========================
pipeline = joblib.load("models/sentiment_pipeline_es.joblib")

# =========================
# MODELOS DE ENTRADA / SALIDA
# =========================
class TextInput(BaseModel):
    text: str = Field(..., min_length=1, description="Texto a analizar")

class BatchTextInput(BaseModel):
    texts: List[str] = Field(..., min_items=1, description="Lista de textos a analizar")

class Prevision(str, Enum):
    POSITIVO = "POSITIVO"
    NEGATIVO = "NEGATIVO"
    NEUTRO = "NEUTRO"

class PredictResponse(BaseModel):
    prevision: Prevision
    probabilidad: float = Field(..., ge=0.0, le=1.0)

class BatchPredictResponse(BaseModel):
    results: List[PredictResponse]

# =========================
# CONFIGURACIÓN FASTAPI
# =========================
app = FastAPI(
    title="Sentiment DS API",
    version="1.0.0",
    description="Microservicio de análisis de sentimiento con reglas de negocio"
)

# =========================
# CONSTANTES DE NEGOCIO
# =========================
CONFIDENCE_THRESHOLD = 0.65

POSITIVE_EMOJIS = ["😄", "😁", "😊", "😍", "❤️", "👍"]
NEGATIVE_EMOJIS = ["😡", "😠", "😞", "😢", "👎"]

QUESTION_WORDS = r"\b(podría|quizá|quizas|tal vez|será|seria)\b"

# =========================
# ENDPOINTS BASE
# =========================
@app.get("/")
def root():
    return {"message": "API funcionando correctamente 🚀"}

@app.get("/health")
def health():
    return {"status": "OK"}

# =========================
# ENDPOINT PREDICCIÓN SIMPLE
# =========================
@app.post("/predict", response_model=PredictResponse)
def predict(data: TextInput):
    prevision, score = analyze_sentiment(data.text)
    return {"prevision": prevision, "probabilidad": score}

# =========================
# ENDPOINT PREDICCIÓN POR LOTE
# =========================
@app.post("/predict/batch", response_model=BatchPredictResponse)
def predict_batch(data: BatchTextInput):
    results = []

    for text in data.texts:
        prevision, score = analyze_sentiment(text)
        results.append(
            PredictResponse(prevision=prevision, probabilidad=score)
        )

    return {"results": results}

# =========================
# FUNCIÓN CENTRAL DE NEGOCIO
# =========================
def analyze_sentiment(text: str):
    # =========================
    # NORMALIZACIÓN
    # =========================
    text = text.strip().upper()

    # =========================
    # PREDICCIÓN DEL MODELO
    # =========================
    prediction = pipeline.predict([text])[0]
    probabilities = pipeline.predict_proba([text])[0]
    confidence = float(max(probabilities))

    prediction = prediction.upper()

    # =========================
    # REGLA 1: UMBRAL DE CONFIANZA
    # =========================
    if confidence < CONFIDENCE_THRESHOLD:
        return Prevision.NEUTRO, confidence

    # =========================
    # REGLA 2: EMOJIS
    # =========================
    if any(e in text for e in POSITIVE_EMOJIS):
        return Prevision.POSITIVO, min(confidence + 0.1, 1.0)

    if any(e in text for e in NEGATIVE_EMOJIS):
        return Prevision.NEGATIVO, min(confidence + 0.1, 1.0)

    # =========================
    # REGLA 3: PREGUNTAS / DUDA
    # =========================
    if "?" in text or re.search(QUESTION_WORDS.upper(), text):
        return Prevision.NEUTRO, confidence

    # =========================
    # SALIDA FINAL
    # =========================
    if prediction == "POSITIVO":
        return Prevision.POSITIVO, confidence
    elif prediction == "NEGATIVO":
        return Prevision.NEGATIVO, confidence
    else:
        return Prevision.NEUTRO, confidence
