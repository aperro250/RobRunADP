"""Сервис мониторинга. Пока заготовка: сюда подключим capture и recognition."""


class MonitorService:
    available = False

    def start(self, window_title, wanted):
        raise NotImplementedError

    def stop(self):
        pass
