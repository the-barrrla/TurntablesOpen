"""Скрипты ритуала в Node.js, без рабочей базы: сцена (очередь входов, финал по часам хозяина, знамёна),
телевизор и планшет участника — что они делают по ответам сервера; касание своего предмета каждой заставки."""
import pathlib
import subprocess

for script in ("ritual_scene.cjs", "ritual_tv.cjs", "ritual_player.cjs", "ritual_touch.cjs"):
    subprocess.run(["node", str(pathlib.Path(__file__).with_name(script))], check=True)
print("ALL OK")
