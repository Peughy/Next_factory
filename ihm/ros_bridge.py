"""Pont ROS 2 -> IHM Flask.

Écoute les topics publiés par le paquet `maison_connecte` :
  - /temperature   (sensor_msgs/Temperature) : Capteur_Temperature
  - /TopicDetFum   (std_msgs/Bool)           : Detecteur_Fumee
  - /rfid/result   (std_msgs/String)         : RFID ("UID : x | ACCES AUTORISE")

Chaque message reçu est transmis à un callback fourni par app.py, qui met
à jour l'état affiché dans l'interface.
Si rclpy n'est pas installé (PC Windows, par exemple), start() renvoie False
et l'IHM reste en mode démonstration.
"""

from __future__ import annotations

import threading
from typing import Callable

try:
    import rclpy
    from rclpy.node import Node
    from sensor_msgs.msg import Temperature
    from std_msgs.msg import Bool, String

    ROS_AVAILABLE = True
except ImportError:  # pas d'environnement ROS 2 sourcé
    ROS_AVAILABLE = False


def parse_rfid(text: str) -> tuple[str, bool]:
    """'UID : 51-28-15-45-13 | ACCES AUTORISE' -> ('51-28-15-45-13', True)."""
    uid_part, _, result = text.partition("|")
    uid = uid_part.split(":", 1)[-1].strip() or text.strip()
    authorized = "AUTORISE" in result.upper() and "REFUSE" not in result.upper()
    return uid, authorized


def start(
    on_temperature: Callable[[float], None],
    on_smoke: Callable[[bool], None],
    on_rfid: Callable[[str, bool], None],
) -> bool:
    """Démarre le nœud ROS 2 dans un thread. Renvoie True si ROS est actif."""
    if not ROS_AVAILABLE:
        return False

    class IhmBridge(Node):
        def __init__(self) -> None:
            super().__init__("ihm_bridge")
            self.create_subscription(Temperature, "/temperature", self._temperature, 10)
            self.create_subscription(Bool, "/TopicDetFum", self._smoke, 10)
            self.create_subscription(String, "/rfid/result", self._rfid, 10)
            self.get_logger().info("Pont IHM demarre : ecoute /temperature, /TopicDetFum, /rfid/result")

        def _temperature(self, msg: Temperature) -> None:
            on_temperature(float(msg.temperature))

        def _smoke(self, msg: Bool) -> None:
            on_smoke(bool(msg.data))

        def _rfid(self, msg: String) -> None:
            uid, authorized = parse_rfid(msg.data)
            on_rfid(uid, authorized)

    # rclpy.init() doit être appelé depuis le thread principal (gestion des signaux).
    rclpy.init()
    node = IhmBridge()

    def _spin() -> None:
        try:
            rclpy.spin(node)
        except Exception:  # arrêt de l'application
            pass

    threading.Thread(target=_spin, daemon=True, name="ros-spin").start()
    return True
