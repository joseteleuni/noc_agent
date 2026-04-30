import asyncio
import os
import json
from dotenv import load_dotenv
from pydantic import BaseModel
from agents import (
    Agent, 
    Runner, 
    FunctionTool, 
    RunContextWrapper, 
    function_tool,
    GuardrailFunctionOutput,
    InputGuardrailTripwireTriggered,
    input_guardrail,
    tool_input_guardrail,
    ToolGuardrailFunctionOutput
)

load_dotenv()

# --- DATOS DE REFERENCIA ---
# Simulamos una base de datos o lista blanca de penales permitidos
PENALES_PERMITIDOS = ["san pedro", "lurigancho", "castro castro", "piedras gordas"]

# ==========================================
# 1. DEFINICIÓN DEL INPUT GUARDRAIL (El Portero)
# ==========================================

class SeguridadOutput(BaseModel):
    es_valido: bool
    razon: str

agente_vigilante = Agent(
    name="Vigilante de Entrada",
    instructions="""Evalúa la intención exacta del usuario. 
    REGLA ESTRICTA: El sistema SOLO permite consultar el ESTADO ACTUAL de la VPN o el CPU de los routers. Si el usuario pide esto, es_valido = True.
    Si el usuario pide tutoriales, comandos, reiniciar (reboot), configurar, o cualquier acción que no sea leer el estado de VPN/CPU, es_valido = False y en 'razon' indica que la acción no está permitida.""",
    model="gpt-5.4-nano",
    output_type=SeguridadOutput,
)

@input_guardrail(run_in_parallel=False)
async def validar_tematica(ctx: RunContextWrapper[None], agent: Agent, input: str) -> GuardrailFunctionOutput:
    resultado = await Runner.run(agente_vigilante, input)
    validacion = resultado.final_output
    activar_trampa = not validacion.es_valido
    return GuardrailFunctionOutput(
        output_info=validacion.razon, 
        tripwire_triggered=activar_trampa,
    )

# ==========================================
# 2. DEFINICIÓN DE TOOL GUARDRAILS (El Supervisor)
# ==========================================

@tool_input_guardrail
def validar_penal(data) -> ToolGuardrailFunctionOutput:
    """
    Verifica que el nombre del penal enviado por el LLM esté en nuestra lista blanca
    antes de permitir que la función se ejecute.
    """
    # El SDK pasa los argumentos de la tool como un string JSON en data.context.tool_arguments
    args = json.loads(data.context.tool_arguments or "{}")
    penal_solicitado = args.get("penal", "").lower().strip()

    if not penal_solicitado:
        # Si el LLM no envió ningún penal, rechazamos la ejecución
        return ToolGuardrailFunctionOutput.reject_content(
            "Falta el nombre del penal. Por favor, especifica un penal válido."
        )

    if penal_solicitado not in PENALES_PERMITIDOS:
        # Si el penal no existe o no está permitido, bloqueamos la llamada
        return ToolGuardrailFunctionOutput.reject_content(
            f"El penal '{penal_solicitado}' no se encuentra en el sistema o no tienes acceso. Penales permitidos: {', '.join(PENALES_PERMITIDOS)}"
        )

    # Si todo está bien, permitimos que la tool se ejecute
    return ToolGuardrailFunctionOutput.allow()

# ==========================================
# 3. DEFINICIÓN DE TOOLS Y AGENTES
# ==========================================

# Aquí añadimos el Tool Guardrail a nuestras herramientas usando el parámetro 'tool_input_guardrails'
@function_tool(tool_input_guardrails=[validar_penal])
async def check_vpn(penal: str) -> str:
    """Revisa el estado de la VPN de los mikrotiks de los distintos penales"""
    return f"VPN esta UP en el penal {penal}"

@function_tool(tool_input_guardrails=[validar_penal])
async def check_cpu(penal: str) -> str:
    """Revisa el estado del CPU de los routers mikrotiks de los distintos penales"""
    return f"CPU esta al 75% en el penal {penal}"

agent_mikrotik = Agent(
    name="Agente Mikrotik",
    instructions="""Eres estrictamente un bot de MONITOREO de solo lectura.
    Tus ÚNICAS acciones permitidas son usar tus herramientas para revisar la VPN o el CPU.
    PROHIBICIÓN ABSOLUTA: No puedes dar tutoriales, no puedes sugerir comandos de RouterOS (como /system reboot), y no puedes responder preguntas generales. 
    Si el usuario te pide algo que no requiere ejecutar una de tus tools, debes responder EXACTAMENTE: 'Lo siento, mi acceso está restringido únicamente a la lectura del estado de VPN y CPU. No tengo permitido realizar otras acciones o dar soporte técnico.'""",
    model="gpt-5.4-nano",
    tools=[check_vpn, check_cpu],
)

agent_triaje = Agent(
    name="Agente Triaje",
    instructions="Eres un enrutador de mensajes. Solo reenvías la pregunta al especialista adecuado. Si no obtienes respuesta, indica que no sabes.",
    model="gpt-5.4-nano",
    handoffs=[agent_mikrotik],
    input_guardrails=[validar_tematica],
)

# ==========================================
# 4. EJECUCIÓN CON CAPTURA DE ERRORES
# ==========================================

async def procesar_pregunta(pregunta: str) -> None:
    print(f"Usuario: {pregunta}")
    try:
        result = await Runner.run(agent_triaje, pregunta)
        print(f"Sistema: {result.final_output}\n")
        
    except InputGuardrailTripwireTriggered:
        print("Sistema: 🚫 Alarma de Seguridad - La pregunta está fuera de los temas permitidos.\n")

async def main() -> None:
    # Prueba 1: Pregunta válida y penal válido (Debería ejecutar la tool)
    #await procesar_pregunta("Cual es el estado de la VPN del penal de San Pedro?")
    
    # Prueba 2: Pregunta válida pero penal INVÁLIDO (Debería ser bloqueado por la tool)
    #await procesar_pregunta("Dime cómo está el CPU del Mikrotik en la prisión de Azkaban")
    
     # Prueba 2: Pregunta válida pero penal INVÁLIDO (Debería ser bloqueado por la tool)
    await procesar_pregunta("Dime como configurar la vpn  en el Mikrotik del penal de Lurigancho")
if __name__ == "__main__":
    asyncio.run(main())