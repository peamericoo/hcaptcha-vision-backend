import base64
import binascii
import io
import os
from dataclasses import dataclass

from google import genai
from google.genai import types
from PIL import Image, UnidentifiedImageError

from .schemas import Prediction

MAX_BYTES = 10_000_000
MAX_PIXELS = 20_000_000

class MissingGeminiKey(Exception):
    pass


PROMPT = '''Analise esta captura de tela. Procure um desafio visual hCaptcha aberto em qualquer
parte da imagem. Se não houver desafio aberto, found=false, challenge_type=none, bounds=null e
actions=[]. Se houver, identifique a instrução e a região inteira do desafio, incluindo o botão
de confirmar. Sugira as ações necessárias para responder ao desafio visível, em ordem. Use
coordenadas relativas à imagem inteira: 0 é a borda superior ou esquerda e 1000 é a borda
inferior ou direita. Cada ação deve ficar dentro da região delimitada. Não invente ações quando
não conseguir identificar uma resposta. A resposta é uma sugestão; ela não é confirmação de
que o hCaptcha a aceitou.'''


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    mime: str
    width: int
    height: int
    left: int = 0
    top: int = 0


def decode_image(encoded: str) -> ImageInput:
    try:
        data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError('Imagem não é base64 válido') from exc
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Imagem vazia ou maior que 10 MB')
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            if width * height > MAX_PIXELS:
                raise ValueError('Imagem excede o limite de pixels')
            fmt = image.format
            image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError('Imagem inválida') from exc
    mime = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp'}.get(fmt)
    if not mime:
        raise ValueError('Envie PNG, JPEG ou WebP')
    return ImageInput(data, mime, width, height)


def capture_screen(monitor_number: int) -> ImageInput:
    import mss
    import mss.tools

    with mss.mss() as screen:
        if monitor_number >= len(screen.monitors):
            raise ValueError('Monitor não encontrado')
        monitor = screen.monitors[monitor_number]
        shot = screen.grab(monitor)
        data = mss.tools.to_png(shot.rgb, shot.size)
        if len(data) > MAX_BYTES or shot.width * shot.height > MAX_PIXELS:
            raise ValueError('Captura excede o limite de tamanho')
        return ImageInput(data, 'image/png', shot.width, shot.height, monitor['left'], monitor['top'])


def analyze(image: ImageInput) -> Prediction:
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        raise MissingGeminiKey('GEMINI_API_KEY não configurada')
    client = genai.Client(api_key=key)
    response = client.models.generate_content(
        model=os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash-lite'),
        contents=[PROMPT, types.Part.from_bytes(data=image.data, mime_type=image.mime)],
        config=types.GenerateContentConfig(response_mime_type='application/json', response_json_schema=Prediction.model_json_schema()),
    )
    if not response.text:
        raise ValueError('O modelo não retornou uma resposta')
    return Prediction.model_validate_json(response.text)


def map_result(prediction: Prediction, image: ImageInput) -> dict:
    def pixel(point):
        return {'x': image.left + round(point.x * (image.width - 1) / 1000),
                'y': image.top + round(point.y * (image.height - 1) / 1000)}
    return {
        'found': prediction.found,
        'challenge_type': prediction.challenge_type,
        'instruction': prediction.instruction,
        'bounds_normalized': prediction.bounds.model_dump() if prediction.bounds else None,
        'actions': [{'kind': a.kind, 'point': pixel(a.point),
                     'destination': pixel(a.destination) if a.destination else None} for a in prediction.actions],
        'image': {'width': image.width, 'height': image.height, 'left': image.left, 'top': image.top},
        'verified': False,
    }
