import os
import time
from datetime import datetime
from dotenv import load_dotenv
from pymodbus.client import ModbusTcpClient
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

PLC_IP = "127.0.0.1"
PLC_PORT = 502


def obtener_turno_actual() -> str:
    hora = datetime.now().hour
    if 6 <= hora < 14:
        return "Mañana"
    elif 14 <= hora < 22:
        return "Tarde"
    return "Noche"


client = ModbusTcpClient(PLC_IP, port=PLC_PORT)
prev_c1, prev_c2, prev_c3 = None, None, None
prev_run = None
tiempo_cambio_estado = time.time()

print("Conectando al PLC virtual en CODESYS...")

if client.connect():
    print("Conexión Modbus establecida. Sincronizando tablas...")
    try:
        while True:
            respuesta = client.read_input_registers(address=0, count=4)
            if not respuesta.isError():
                regs = respuesta.registers
                sistema_activo = bool(regs[0] & 1)
                c1, c2, c3 = regs[1], regs[2], regs[3]
                turno = obtener_turno_actual()
                hoy = datetime.now().strftime("%Y-%m-%d")

                # Inicializar referencias en la primera lectura
                if prev_c1 is None:
                    prev_c1, prev_c2, prev_c3 = c1, c2, c3
                    prev_run = sistema_activo

                # Registrar nuevas piezas clasificadas por zona
                eventos = []
                if c1 > prev_c1:
                    eventos.append({"fecha": hoy, "turno": turno, "zona": "Rampa 1 (Azules)", "cantidad": c1 - prev_c1, "es_defectuosa": False})
                if c2 > prev_c2:
                    eventos.append({"fecha": hoy, "turno": turno, "zona": "Rampa 2 (Verdes)", "cantidad": c2 - prev_c2, "es_defectuosa": False})
                if c3 > prev_c3:
                    eventos.append({"fecha": hoy, "turno": turno, "zona": "Rampa 3 (Rechazo)", "cantidad": c3 - prev_c3, "es_defectuosa": True})

                if eventos:
                    supabase.table("clasificacion").insert(eventos).execute()
                    print(f"[Clasificación] {eventos}")

                # Registrar cambio de estado RUN / STOP con duración en minutos
                if sistema_activo != prev_run:
                    duracion = round((time.time() - tiempo_cambio_estado) / 60.0, 2)
                    estado_txt = "RUN" if prev_run else "STOP"
                    causa = "Operación normal" if prev_run else "Parada de línea (PLC)"
                    supabase.table("estado_linea").insert({
                        "fecha": hoy,
                        "turno": turno,
                        "estado": estado_txt,
                        "causa_parada": causa,
                        "duracion_min": max(duracion, 0.05)
                    }).execute()
                    print(f"[Estado Línea] {estado_txt} durante {duracion} min")
                    tiempo_cambio_estado = time.time()

                prev_c1, prev_c2, prev_c3 = c1, c2, c3
                prev_run = sistema_activo

            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Puente detenido.")
    finally:
        client.close()
else:
    print("No se pudo conectar a 127.0.0.1:502.")
    