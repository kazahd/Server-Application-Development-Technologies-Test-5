import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.room_manager import room_manager

@pytest.fixture
def client():
    room_manager.rooms.clear()
    return TestClient(app)

def test_websocket_connect_valid(client):
    with client.websocket_connect("/ws/rooms/test?username=alice") as websocket:
        data = websocket.receive_json()
        assert data["type"] == "system"
        assert "joined" in data["text"]
        assert data["username"] == "alice"

def test_websocket_connect_no_username(client):
    with pytest.raises(Exception):
        with client.websocket_connect("/ws/rooms/test"):
            pass

def test_websocket_send_message(client):
    with client.websocket_connect("/ws/rooms/test?username=alice") as websocket:
        # Получаем сообщение о подключении
        system_msg = websocket.receive_json()
        assert system_msg["type"] == "system"
        
        # Отправляем сообщение
        websocket.send_json({"type": "message", "text": "Hello"})
        
        # Получаем ответ
        response = websocket.receive_json()
        assert response["type"] == "message"
        assert response["text"] == "Hello"
        assert response["username"] == "alice"
        assert response["room_id"] == "test"

def test_two_clients_same_room(client):
    with client.websocket_connect("/ws/rooms/test?username=alice") as ws1, \
         client.websocket_connect("/ws/rooms/test?username=bob") as ws2:
        
        # Получаем сообщения о подключении
        msg1 = ws1.receive_json()
        assert msg1["type"] == "system"
        assert msg1["username"] == "alice"
        
        msg2 = ws2.receive_json()
        assert msg2["type"] == "system"
        assert msg2["username"] == "bob"
        
        # Alice также получает сообщение о подключении Bob
        msg3 = ws1.receive_json()
        assert msg3["type"] == "system"
        assert msg3["username"] == "bob"
        assert "joined" in msg3["text"]
        
        # Отправляем сообщение от Alice
        ws1.send_json({"type": "message", "text": "Hi everyone"})
        
        # Получаем сообщение для ws1 (оно придет первым)
        msg_from_ws1 = ws1.receive_json()
        assert msg_from_ws1["type"] == "message"
        assert msg_from_ws1["text"] == "Hi everyone"
        assert msg_from_ws1["username"] == "alice"
        
        # Получаем сообщение для ws2
        msg_from_ws2 = ws2.receive_json()
        assert msg_from_ws2["type"] == "message"
        assert msg_from_ws2["text"] == "Hi everyone"
        assert msg_from_ws2["username"] == "alice"

def test_different_rooms(client):
    with client.websocket_connect("/ws/rooms/room1?username=alice") as ws1, \
         client.websocket_connect("/ws/rooms/room2?username=bob") as ws2:
        
        # Получаем сообщения о подключении
        ws1.receive_json()  # alice joined room1
        ws2.receive_json()  # bob joined room2
        
        # Отправляем сообщение в room1
        ws1.send_json({"type": "message", "text": "Only room1"})
        
        # ws1 получает свое сообщение
        msg1 = ws1.receive_json()
        assert msg1["text"] == "Only room1"
        
        # ws2 не должно получить сообщение (таймаут)
        with pytest.raises(Exception):  # ожидаем ошибку при попытке получить сообщение
            ws2.receive_json(timeout=0.5)

def test_message_too_long(client):
    with client.websocket_connect("/ws/rooms/test?username=alice") as websocket:
        # Получаем сообщение о подключении
        websocket.receive_json()
        
        # Отправляем слишком длинное сообщение
        long_text = "a" * 301
        websocket.send_json({"type": "message", "text": long_text})
        
        # Получаем ошибку
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert "too long" in error["detail"].lower()

def test_room_users_endpoint(client):
    with client.websocket_connect("/ws/rooms/test?username=alice") as ws1, \
         client.websocket_connect("/ws/rooms/test?username=bob") as ws2:
        
        # Ждем пока все подключатся
        ws1.receive_json()  # alice joined
        ws2.receive_json()  # bob joined
        ws1.receive_json()  # bob joined (alice получает уведомление)
        
        # Проверяем список пользователей
        response = client.get("/rooms/test/users")
        assert response.status_code == 200
        data = response.json()
        assert data["room_id"] == "test"
        assert set(data["users"]) == {"alice", "bob"}
        
        # Отключаем одного пользователя
        ws2.close()
        
        # Даем время на обработку отключения
        import time
        time.sleep(0.1)
        
        # Проверяем обновленный список
        response = client.get("/rooms/test/users")
        assert response.status_code == 200
        data = response.json()
        assert data["users"] == ["alice"]

def test_multiple_messages(client):
    """Тест на несколько сообщений подряд"""
    with client.websocket_connect("/ws/rooms/test?username=alice") as websocket:
        websocket.receive_json()  # system message
        
        messages = ["Hello", "How are you?", "Goodbye"]
        for msg in messages:
            websocket.send_json({"type": "message", "text": msg})
            response = websocket.receive_json()
            assert response["type"] == "message"
            assert response["text"] == msg

def test_three_clients_in_room(client):
    """Тест с тремя клиентами в одной комнате"""
    with client.websocket_connect("/ws/rooms/test?username=alice") as ws1, \
         client.websocket_connect("/ws/rooms/test?username=bob") as ws2, \
         client.websocket_connect("/ws/rooms/test?username=charlie") as ws3:
        
        # Получаем все системные сообщения
        ws1.receive_json()  # alice joined
        ws2.receive_json()  # bob joined
        ws1.receive_json()  # bob joined (для alice)
        ws3.receive_json()  # charlie joined
        ws1.receive_json()  # charlie joined (для alice)
        ws2.receive_json()  # charlie joined (для bob)
        
        # Отправляем сообщение от bob
        ws2.send_json({"type": "message", "text": "Hello everyone!"})
        
        # Все три клиента должны получить сообщение
        msg1 = ws1.receive_json()
        msg2 = ws2.receive_json()
        msg3 = ws3.receive_json()
        
        assert msg1["text"] == "Hello everyone!"
        assert msg1["username"] == "bob"
        assert msg2["text"] == "Hello everyone!"
        assert msg2["username"] == "bob"
        assert msg3["text"] == "Hello everyone!"
        assert msg3["username"] == "bob"