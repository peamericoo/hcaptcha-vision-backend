from .schemas import Prediction
from .vision import ImageInput


def execute_actions(prediction: Prediction, image: ImageInput, monitor: int) -> int:
    # A escala do monitor principal é explicitamente convertida para coordenadas lógicas.
    # Não se presume um mapeamento correto entre monitores secundários e eventos do mouse.
    if monitor != 1 or image.left != 0 or image.top != 0:
        raise ValueError('Execução de mouse disponível apenas no monitor principal na origem')
    if not prediction.found or prediction.challenge_type in ('none', 'other') or not prediction.actions:
        raise ValueError('Não há ações identificadas para executar')
    import pyautogui

    width, height = pyautogui.size()

    def position(point):
        return (round(point.x * (width - 1) / 1000), round(point.y * (height - 1) / 1000))

    count = 0
    for action in prediction.actions:
        x, y = position(action.point)
        if action.kind == 'drag':
            destination_x, destination_y = position(action.destination)
            pyautogui.moveTo(x, y, duration=0.15)
            pyautogui.dragTo(destination_x, destination_y, duration=0.6, button='left')
        else:
            pyautogui.click(x, y)
        count += 1
    return count
