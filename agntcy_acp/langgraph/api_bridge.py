# Copyright AGNTCY Contributors (https://github.com/agntcy)
# SPDX-License-Identifier: Apache-2.0
import asyncio
from typing import Any, Optional

import aiohttp
import requests
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field

from agntcy_acp.langgraph import acp_node


class APIBridgeInput(BaseModel):
    query: str = Field(
        ..., description="Query for the API bridge agent in natural language"
    )


class APIBridgeOutput(BaseModel):
    result: str = Field(..., description="API response from API bridge agent")


class APIBridgeAgentNode(acp_node.ACPNode):
    """
    An ACP node that enables using remotely the API bridge agent in a LangGraph
    multi agent software
    """

    def __init__(
        self,
        name: str,
        hostname: str,
        service_name: str,
        input_path: str,
        output_path: str,
        service_api_key: str,
        input_type: Any = APIBridgeInput,
        output_type: Any = APIBridgeOutput,
        apikey: Optional[str] = None,
        timeout: Optional[int] = 30,
        max_retries: int = 3,
    ):
        self.__name__ = name
        self.hostname = hostname
        self.apikey = apikey
        self.service_name = service_name
        # API Bridge agent requires the endpoint to end with '/'
        if not self.service_name.endswith("/"):
            self.service_name += "/"
        self.inputType = input_type
        self.outputType = output_type
        self.inputPath = input_path
        self.outputPath = output_path
        self.service_api_key = service_api_key
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_retries = max_retries
        # Reusable session for connection pooling (created on first use)
        self._session: Optional[aiohttp.ClientSession] = None

    def invoke(self, state: Any, config: RunnableConfig) -> Any:
        api_bridge_input = self._extract_input(state)

        # TODO: Merge config with runnable config
        headers = {
            "Authorization": f"Bearer {self.service_api_key}",
            "Content-Type": "application/nlq",
        }
        r = requests.post(
            f"{self.hostname}/{self.service_name}",
            headers=headers,
            data=api_bridge_input["query"],
        )
        r.raise_for_status()
        response = r.text
        if not response:
            response = f"Operation performed: {r.url} Result{r.status_code}"
        output = APIBridgeOutput(result=response)
        self._set_output(state, self.outputType.model_validate(output.model_dump()))

        return state

    async def ainvoke(self, state: Any, config: RunnableConfig) -> Any:
        api_bridge_input = self._extract_input(state)

        # TODO: Merge config with runnable config
        headers = {
            "Authorization": f"Bearer {self.service_api_key}",
            "Content-Type": "application/nlq",
        }
        
        url = f"{self.hostname}/{self.service_name}"
        
        # Implement retry logic with exponential backoff
        last_error = None
        for attempt in range(self.max_retries):
            try:
                # Create session if not exists (connection pooling pattern)
                if self._session is None:
                    self._session = aiohttp.ClientSession(
                        timeout=self.timeout,
                        connector=aiohttp.TCPConnector(
                            limit=100,  # Connection pool size
                            ttl_dns_cache=300,  # DNS cache timeout
                        )
                    )
                
                async with self._session.post(
                    url,
                    headers=headers,
                    data=api_bridge_input["query"],
                ) as response:
                    response.raise_for_status()
                    response_text = await response.text()
                    
                    if not response_text:
                        response_text = f"Operation performed: {response.url} Result{response.status}"
                        
                    output = APIBridgeOutput(result=response_text)
                    self._set_output(state, self.outputType.model_validate(output.model_dump()))
                    
                    return state
                    
            except aiohttp.ClientError as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    # Exponential backoff with jitter
                    await asyncio.sleep(2 ** attempt + 0.1 * (attempt + 1))
                    continue
                
        # If all retries failed, raise the last error with context
        if last_error:
            raise aiohttp.ClientError(
                f"Failed to call API Bridge after {self.max_retries} attempts: {str(last_error)}"
            ) from last_error
    
    async def __aenter__(self):
        """Support async context manager for proper session cleanup"""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Ensure session is properly closed"""
        if self._session:
            await self._session.close()
            self._session = None
