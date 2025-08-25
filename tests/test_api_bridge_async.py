# Copyright AGNTCY Contributors (https://github.com/agntcy)
# SPDX-License-Identifier: Apache-2.0
import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from agntcy_acp.langgraph.api_bridge import (
    APIBridgeAgentNode,
    APIBridgeInput,
    APIBridgeOutput,
)


class TestState(BaseModel):
    input: APIBridgeInput
    output: APIBridgeOutput


@pytest.mark.asyncio
async def test_api_bridge_ainvoke():
    """Test that ainvoke properly uses async HTTP calls"""
    # Setup
    node = APIBridgeAgentNode(
        name="test_bridge",
        hostname="https://api.example.com",
        service_name="test-service/",
        input_path="input",
        output_path="output",
        service_api_key="test-key-123",
    )
    
    state = TestState(
        input=APIBridgeInput(query="What is the weather?"),
        output=APIBridgeOutput(result="")
    )
    
    config = RunnableConfig()
    
    # Mock the aiohttp response
    mock_response_text = "The weather is sunny with a high of 75°F"
    
    with patch("aiohttp.ClientSession") as mock_session:
        # Create async context managers for the session and response
        mock_response = AsyncMock()
        mock_response.text = AsyncMock(return_value=mock_response_text)
        mock_response.raise_for_status = Mock()
        mock_response.url = "https://api.example.com/test-service/"
        mock_response.status = 200
        
        mock_post = AsyncMock(return_value=mock_response)
        mock_post.__aenter__ = AsyncMock(return_value=mock_response)
        mock_post.__aexit__ = AsyncMock(return_value=None)
        
        mock_session_instance = AsyncMock()
        mock_session_instance.post = Mock(return_value=mock_post)
        
        mock_session_context = AsyncMock()
        mock_session_context.__aenter__ = AsyncMock(return_value=mock_session_instance)
        mock_session_context.__aexit__ = AsyncMock(return_value=None)
        
        mock_session.return_value = mock_session_context
        
        # Execute
        result = await node.ainvoke(state, config)
        
        # Verify
        assert result is state
        assert state.output.result == mock_response_text
        
        # Verify the HTTP call was made with correct parameters
        mock_session_instance.post.assert_called_once_with(
            "https://api.example.com/test-service/",
            headers={
                "Authorization": "Bearer test-key-123",
                "Content-Type": "application/nlq",
            },
            data="What is the weather?",
        )


@pytest.mark.asyncio
async def test_api_bridge_ainvoke_empty_response():
    """Test that ainvoke handles empty responses correctly"""
    # Setup
    node = APIBridgeAgentNode(
        name="test_bridge",
        hostname="https://api.example.com",
        service_name="test-service",  # Note: will add trailing slash
        input_path="input",
        output_path="output",
        service_api_key="test-key-123",
    )
    
    state = TestState(
        input=APIBridgeInput(query="Perform operation"),
        output=APIBridgeOutput(result="")
    )
    
    config = RunnableConfig()
    
    # Mock empty response
    with patch("aiohttp.ClientSession") as mock_session:
        mock_response = AsyncMock()
        mock_response.text = AsyncMock(return_value="")
        mock_response.raise_for_status = Mock()
        mock_response.url = "https://api.example.com/test-service/"
        mock_response.status = 204
        
        mock_post = AsyncMock(return_value=mock_response)
        mock_post.__aenter__ = AsyncMock(return_value=mock_response)
        mock_post.__aexit__ = AsyncMock(return_value=None)
        
        mock_session_instance = AsyncMock()
        mock_session_instance.post = Mock(return_value=mock_post)
        
        mock_session_context = AsyncMock()
        mock_session_context.__aenter__ = AsyncMock(return_value=mock_session_instance)
        mock_session_context.__aexit__ = AsyncMock(return_value=None)
        
        mock_session.return_value = mock_session_context
        
        # Execute
        result = await node.ainvoke(state, config)
        
        # Verify
        assert result is state
        assert state.output.result == "Operation performed: https://api.example.com/test-service/ Result204"


@pytest.mark.asyncio
async def test_api_bridge_ainvoke_http_error():
    """Test that ainvoke properly propagates HTTP errors"""
    # Setup
    node = APIBridgeAgentNode(
        name="test_bridge",
        hostname="https://api.example.com",
        service_name="test-service/",
        input_path="input",
        output_path="output",
        service_api_key="test-key-123",
    )
    
    state = TestState(
        input=APIBridgeInput(query="Bad request"),
        output=APIBridgeOutput(result="")
    )
    
    config = RunnableConfig()
    
    # Mock error response
    with patch("aiohttp.ClientSession") as mock_session:
        mock_response = AsyncMock()
        mock_response.text = AsyncMock(return_value="Bad Request")
        mock_response.raise_for_status = Mock(
            side_effect=aiohttp.ClientResponseError(
                request_info=Mock(),
                history=(),
                status=400,
                message="Bad Request",
                headers={}
            )
        )
        
        mock_post = AsyncMock(return_value=mock_response)
        mock_post.__aenter__ = AsyncMock(return_value=mock_response)
        mock_post.__aexit__ = AsyncMock(return_value=None)
        
        mock_session_instance = AsyncMock()
        mock_session_instance.post = Mock(return_value=mock_post)
        
        mock_session_context = AsyncMock()
        mock_session_context.__aenter__ = AsyncMock(return_value=mock_session_instance)
        mock_session_context.__aexit__ = AsyncMock(return_value=None)
        
        mock_session.return_value = mock_session_context
        
        # Execute and verify error is raised
        with pytest.raises(aiohttp.ClientResponseError) as exc_info:
            await node.ainvoke(state, config)
        
        assert exc_info.value.status == 400


def test_sync_async_consistency():
    """Test that invoke and ainvoke have consistent behavior"""
    # This test ensures that the sync and async methods maintain the same interface
    node = APIBridgeAgentNode(
        name="test_bridge",
        hostname="https://api.example.com",
        service_name="test-service/",
        input_path="input",
        output_path="output",
        service_api_key="test-key-123",
    )
    
    # Check that both methods exist and have similar signatures
    assert hasattr(node, 'invoke')
    assert hasattr(node, 'ainvoke')
    
    # Check that ainvoke is a coroutine
    assert asyncio.iscoroutinefunction(node.ainvoke)
    assert not asyncio.iscoroutinefunction(node.invoke)