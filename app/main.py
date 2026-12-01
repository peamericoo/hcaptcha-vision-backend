import hmac
import os
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import executor, vision
from .schemas import AnalyzeRequest, CaptureRequest, SolveRequest

app = FastAPI(title='hCaptcha Vision Backend', version='0.1.0', docs_url=None, redoc_url=None)
bearer = HTTPBearer(auto_error=False)


def authorize(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    expected = os.environ.get('BACKEND_TOKEN', '')
    if not expected:
        raise HTTPException(status_code=503, detail='BACKEND_TOKEN não configurado')
    if not credentials or not hmac.compare_digest(credentials.credentials.encode(), expected.encode()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Não autorizado')


def process(image: vision.ImageInput):
    try:
        return vision.map_result(vision.analyze(image), image)
    except vision.MissingGeminiKey as exc:
        raise HTTPException(status_code=503, detail='Chave Gemini não configurada') from exc
    except Exception as exc:
        # O erro do provedor pode incluir dados sensíveis: não devolvê-lo ao cliente.
        raise HTTPException(status_code=502, detail='Não foi possível analisar a imagem') from exc


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.post('/analyze', dependencies=[Depends(authorize)])
def analyze(request: AnalyzeRequest):
    try:
        image = vision.decode_image(request.image_base64)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return process(image)


@app.post('/capture', dependencies=[Depends(authorize)])
def capture(request: CaptureRequest):
    try:
        image = vision.capture_screen(request.monitor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail='Falha na captura; confira as permissões de tela') from exc
    return process(image)


@app.post('/solve', dependencies=[Depends(authorize)])
def solve(request: SolveRequest):
    try:
        image = vision.capture_screen(request.monitor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail='Falha na captura; confira as permissões de tela') from exc
    try:
        prediction = vision.analyze(image)
    except vision.MissingGeminiKey as exc:
        raise HTTPException(status_code=503, detail='Chave Gemini não configurada') from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail='Não foi possível analisar a imagem') from exc
    result = vision.map_result(prediction, image)
    try:
        result['executed_actions'] = executor.execute_actions(prediction, image, request.monitor) if request.execute else 0
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail='Não foi possível executar as ações') from exc
    return result
