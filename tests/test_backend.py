import base64
import io

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.schemas import Prediction
from app import vision

client = TestClient(app)


def image_base64():
    data = io.BytesIO()
    Image.new('RGB', (100, 50), 'white').save(data, format='PNG')
    return base64.b64encode(data.getvalue()).decode()


def test_authentication_and_missing_configuration(monkeypatch):
    monkeypatch.delenv('BACKEND_TOKEN', raising=False)
    assert client.post('/analyze', json={'image_base64': image_base64()}).status_code == 503
    monkeypatch.setenv('BACKEND_TOKEN', 'local-test-token')
    assert client.post('/analyze', json={'image_base64': image_base64()}).status_code == 401


def test_analyze_maps_coordinates_without_claiming_verification(monkeypatch):
    monkeypatch.setenv('BACKEND_TOKEN', 'local-test-token')
    prediction = Prediction.model_validate({'found': True, 'challenge_type': 'point', 'instruction': 'exemplo',
        'bounds': {'left': 100, 'top': 100, 'right': 900, 'bottom': 900},
        'actions': [{'kind': 'click', 'point': {'x': 500, 'y': 500}}]})
    monkeypatch.setattr(vision, 'analyze', lambda image: prediction)
    result = client.post('/analyze', headers={'Authorization': 'Bearer local-test-token'}, json={'image_base64': image_base64()})
    assert result.status_code == 200
    assert result.json()['actions'][0]['point'] == {'x': 50, 'y': 24}
    assert result.json()['verified'] is False


def test_rejects_invalid_image_and_out_of_bounds_action(monkeypatch):
    monkeypatch.setenv('BACKEND_TOKEN', 'local-test-token')
    result = client.post('/analyze', headers={'Authorization': 'Bearer local-test-token'}, json={'image_base64': 'invalid!'})
    assert result.status_code == 400
    import pytest
    with pytest.raises(ValueError):
        Prediction.model_validate({'found': True, 'challenge_type': 'point', 'instruction': 'exemplo',
            'bounds': {'left': 100, 'top': 100, 'right': 900, 'bottom': 900},
            'actions': [{'kind': 'click', 'point': {'x': 99, 'y': 500}}]})


def test_solve_executes_only_when_requested(monkeypatch):
    monkeypatch.setenv('BACKEND_TOKEN', 'local-test-token')
    image = vision.decode_image(image_base64())
    prediction = Prediction.model_validate({'found': True, 'challenge_type': 'point', 'instruction': 'exemplo',
        'bounds': {'left': 100, 'top': 100, 'right': 900, 'bottom': 900},
        'actions': [{'kind': 'click', 'point': {'x': 500, 'y': 500}}]})
    calls = []
    monkeypatch.setattr(vision, 'capture_screen', lambda monitor: image)
    monkeypatch.setattr(vision, 'analyze', lambda actual: prediction)
    monkeypatch.setattr('app.executor.execute_actions', lambda *args: calls.append(args) or 1)
    headers = {'Authorization': 'Bearer local-test-token'}
    assert client.post('/solve', headers=headers, json={'monitor': 1}).json()['executed_actions'] == 0
    result = client.post('/solve', headers=headers, json={'monitor': 1, 'execute': True})
    assert result.status_code == 200
    assert result.json()['executed_actions'] == 1
    assert result.json()['verified'] is False
    assert len(calls) == 1


def test_executor_scales_normalized_point_to_logical_screen(monkeypatch):
    import sys
    from types import SimpleNamespace
    from app.executor import execute_actions

    clicks = []
    monkeypatch.setitem(sys.modules, 'pyautogui', SimpleNamespace(size=lambda: (1000, 500),
        click=lambda x, y: clicks.append((x, y))))
    prediction = Prediction.model_validate({'found': True, 'challenge_type': 'point', 'instruction': 'exemplo',
        'bounds': {'left': 0, 'top': 0, 'right': 1000, 'bottom': 1000},
        'actions': [{'kind': 'click', 'point': {'x': 500, 'y': 500}}]})
    assert execute_actions(prediction, vision.decode_image(image_base64()), 1) == 1
    assert clicks == [(500, 250)]
    import pytest
    with pytest.raises(ValueError):
        execute_actions(prediction, vision.decode_image(image_base64()), 2)
