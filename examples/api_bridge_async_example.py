#!/usr/bin/env python3
# Copyright AGNTCY Contributors (https://github.com/agntcy)
# SPDX-License-Identifier: Apache-2.0

"""
Example demonstrating the async capabilities of APIBridgeAgentNode

This example shows how to use the enhanced async implementation that includes:
- Connection pooling for better performance
- Retry logic with exponential backoff
- Proper timeout handling
- Context manager support for cleanup
"""

import asyncio
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from agntcy_acp.langgraph.api_bridge import (
    APIBridgeAgentNode,
    APIBridgeInput,
    APIBridgeOutput,
)


class GraphState(TypedDict):
    """Simple state for the example"""
    query_input: APIBridgeInput
    api_output: APIBridgeOutput


async def main():
    """Example of using APIBridgeAgentNode with async support"""
    
    # Create the API Bridge node with enhanced async features
    api_bridge = APIBridgeAgentNode(
        name="weather_api",
        hostname="https://api.weather.example.com",
        service_name="v1/query",
        input_path="query_input",
        output_path="api_output",
        service_api_key="your-api-key-here",
        timeout=30,  # 30 second timeout
        max_retries=3,  # Retry up to 3 times on failure
    )
    
    # Initial state
    state = GraphState(
        query_input=APIBridgeInput(query="What is the weather in San Francisco?"),
        api_output=APIBridgeOutput(result="")
    )
    
    # Example 1: Simple async invocation
    print("Example 1: Simple async invocation")
    try:
        updated_state = await api_bridge.ainvoke(state, RunnableConfig())
        print(f"Response: {updated_state['api_output'].result}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Example 2: Using as async context manager for proper cleanup
    print("\nExample 2: Using async context manager")
    async with api_bridge:
        try:
            # Multiple queries with connection reuse
            queries = [
                "What is the weather in New York?",
                "What is the weather in London?",
                "What is the weather in Tokyo?",
            ]
            
            for query in queries:
                state["query_input"] = APIBridgeInput(query=query)
                updated_state = await api_bridge.ainvoke(state, RunnableConfig())
                print(f"Query: {query}")
                print(f"Response: {updated_state['api_output'].result}\n")
                
        except Exception as e:
            print(f"Error: {e}")
    # Session automatically cleaned up here
    
    # Example 3: Concurrent requests
    print("\nExample 3: Concurrent requests")
    async def query_weather(city: str, api_bridge: APIBridgeAgentNode):
        state = GraphState(
            query_input=APIBridgeInput(query=f"What is the weather in {city}?"),
            api_output=APIBridgeOutput(result="")
        )
        try:
            result = await api_bridge.ainvoke(state, RunnableConfig())
            return city, result["api_output"].result
        except Exception as e:
            return city, f"Error: {e}"
    
    cities = ["Paris", "Berlin", "Madrid", "Rome", "Amsterdam"]
    
    async with api_bridge:
        # Run all queries concurrently
        tasks = [query_weather(city, api_bridge) for city in cities]
        results = await asyncio.gather(*tasks)
        
        for city, result in results:
            print(f"{city}: {result}")


if __name__ == "__main__":
    # Run the async example
    asyncio.run(main())
    
    print("\n✅ Example completed!")
    print("The async implementation now includes:")
    print("- Connection pooling for efficient HTTP requests")
    print("- Automatic retry with exponential backoff")
    print("- Configurable timeouts")
    print("- Async context manager for proper resource cleanup")