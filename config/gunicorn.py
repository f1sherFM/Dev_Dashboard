from config.container import server_port

bind = f"0.0.0.0:{server_port()}"
workers = 3
