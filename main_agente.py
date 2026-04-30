import asyncio
import os
from dotenv import load_dotenv
from agents import Agent, Runner
from pydantic import BaseModel
from agents import Agent, FunctionTool, RunContextWrapper, function_tool


load_dotenv() # Loads variables from .env into os.environ
#OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")



@function_tool
async def check_vpn(penal: str) -> str:
    """
    Revisa el estado de la VPN de los mikrotiks de los distintos penales
    """
    return f"VPN esta UP en el penal {penal}"

@function_tool
async def check_cpu(penal: str) -> str:
    """
    Revisa el estado del CPU de los routers mikrotiks de los distintos penales
    """
    return f"CPU esta al 75% en el penal {penal}"

agent_mikrotik = Agent(
    name="Agente Mikrotik",
    instructions="Eres un agente que unicamente hace las tools que tiene asociada, no se hace otra cosa mas , ni responde ninguna pregunta fuera de lo que las tools les pregunten",
    model="gpt-5.4-nano",
    tools=[check_vpn,check_cpu],
)


agent_triaje = Agent(
    name="Agente Triaje",
    instructions="Eres un agente de que no responde nada , solo reenvia la pregunta a otro agente , sino obtiene alguna respuesta , simplemente dice que no sabe",
    model="gpt-5.4-nano",
    handoffs=[agent_mikrotik],
)






async def main() -> None:
    result = await Runner.run(agent_triaje, "Cual es el estado de la VPN del penal de San Pedro?", agents=[agent_mikrotik])
    print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())





