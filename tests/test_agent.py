from types import SimpleNamespace

import pytest
from google.genai import types

from app.services.generation import GenerationService
from test_tickets import create_customer


def send(client, question="Please create a ticket", history=None):
    return client.post("/api/support/chat", json={"question": question, "history": history or []})


def use_tool(client, name, arguments):
    generator = GenerationService("test-key", "test-model")
    requests = []

    def generate(**kwargs):
        requests.append(kwargs)
        return types.GenerateContentResponse(candidates=[types.Candidate(
            content=types.Content(role="model", parts=[types.Part(
                function_call=types.FunctionCall(name=name, args=arguments))]))])
    generator.client = SimpleNamespace(models=SimpleNamespace(generate_content=generate), close=lambda: None)
    client.app.state.rag.generator = generator
    return requests


def test_agent_requests_details_and_prepares_but_never_submits(anonymous_client):
    client = anonymous_client
    create_customer(client, "customer@example.com")
    use_tool(client, "ask_for_details", {"question": "What issue are you experiencing?"})
    assert send(client).json()["status"] == "needs_details"
    calls = use_tool(client, "prepare_ticket", {
        "subject": "No connection", "description": "My router has a red LOS light."
    })
    response = send(client, "The router has a red LOS light.", [
        {"role": "user", "text": "Please create a ticket"},
        {"role": "assistant", "text": "What issue are you experiencing?"}
    ])
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "confirmation_required"
    assert body["ticket_draft"]["status"] == "draft"
    assert client.get("/api/tickets").json() == []
    assert calls[0]["config"].automatic_function_calling.disable is True
    assert calls[0]["config"].tool_config.function_calling_config.mode == "ANY"
    assert "red LOS" in calls[0]["contents"]
    assert "Please create a ticket" in calls[0]["contents"]
    ticket = body["ticket_draft"]["ticket_id"]
    assert client.post(f"/api/tickets/{ticket}/confirm").status_code == 200
    use_tool(client, "track_ticket", {"ticket_id": ticket})
    result = send(client, f"Track {ticket}").json()
    assert result["tickets"][0]["status"] == "open"
    use_tool(client, "list_tickets", {})
    assert len(send(client, "Show my tickets").json()["tickets"]) == 1
    create_customer(client, "other@example.com")
    use_tool(client, "track_ticket", {"ticket_id": ticket})
    assert send(client, f"Track {ticket}").json()["tickets"] == []


@pytest.mark.parametrize("name,args", [
    ("confirm_ticket", {}),
    ("prepare_ticket", {"subject":"No connection", "description":"Internet is down", "user_id":"other"}),
    ("track_ticket", {"ticket_id":"not-a-uuid"}),
])
def test_agent_rejects_unapproved_tools_and_invalid_arguments(anonymous_client, name, args):
    create_customer(anonymous_client, "customer@example.com")
    use_tool(anonymous_client, name, args)
    assert send(anonymous_client).status_code == 502
    assert anonymous_client.get("/api/tickets").json() == []


def test_agent_policy_tool_uses_existing_rag_and_citations(client, monkeypatch):
    assert client.post("/api/documents", files={"file": ("policy.txt", b"Customers can cancel.")}).status_code == 201
    monkeypatch.setattr(client.app.state.agent, "choose_tool",
                        lambda request: ("answer_policy_question", {"question":"Can I cancel?"}))
    response = send(client, "Can I cancel?")
    assert response.status_code == 200
    assert response.json()["sources"][0]["source_id"] == "S1"
    assert response.json()["ticket_draft"] is None


def test_agent_requires_authentication(anonymous_client):
    assert send(anonymous_client).status_code == 401


def test_agent_tool_call_through_sdk(anonymous_client, monkeypatch):
    import json
    import httpx
    from google import genai

    client = anonymous_client
    create_customer(client, "customer@example.com")
    requests = []

    def respond(request):
        requests.append(request)
        payload = json.loads(request.content)
        declarations = payload["tools"][0]["functionDeclarations"]
        assert {tool["name"] for tool in declarations} == {
            "answer_policy_question", "prepare_ticket", "track_ticket", "list_tickets", "ask_for_details"}
        assert payload["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
        assert "confirm_ticket" not in str(declarations)
        return httpx.Response(200, json={"candidates": [{"content": {
            "role": "model", "parts": [{"functionCall": {
                "name": "prepare_ticket", "args": {
                    "subject": "No connection", "description": "The connection has stopped working."}
            }}]}, "finishReason": "STOP"}]})

    create_client = genai.Client

    def mock_client(**kwargs):
        kwargs["http_options"].client_args = {"transport": httpx.MockTransport(respond)}
        return create_client(**kwargs)

    monkeypatch.setattr(genai, "Client", mock_client)
    client.app.state.rag.generator = GenerationService("test-key", "test-model")
    result = send(client, "Please open a ticket because my connection stopped working.")
    assert result.status_code == 200
    assert result.json()["ticket_draft"]["status"] == "draft"
    assert len(requests) == 1
    assert client.get("/api/tickets").json() == []
