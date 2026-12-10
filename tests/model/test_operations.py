# Copyright (c) 2026 Christoph Souris

from unittest.mock import AsyncMock, MagicMock

import pytest

from pyc8y.model.managed_object import Device
from pyc8y.model.operation import Operation, Operations, OperationStatus
from pyc8y.types import MimeType

from tests.model.conftest import load_sample_file


@pytest.fixture
def operation_json():
    return load_sample_file("operation.json")


async def test_get_all(operation_json):
    """Verify that Operations.get_all returns parsed Operation objects."""
    c8y = MagicMock()
    c8y.get = AsyncMock(side_effect=[
        {"operations": [operation_json], "statistics": {}},
        {"operations": []},
    ])

    results = await Operations(c8y).get_all()

    assert len(results) == 1
    assert isinstance(results[0], Operation)
    assert results[0].id == operation_json["id"]


async def test_select_params():
    """Verify that select parameters are forwarded to the HTTP call."""
    c8y = MagicMock()
    c8y.get = AsyncMock(return_value={"operations": [], "statistics": {"totalPages": 1}})

    api = Operations(c8y)
    _ = [r async for r in api.select(
        agent_id="A", device_id="D", bulk_id="B",
        status=OperationStatus.PENDING,
        page_number=1,
    )]

    params = dict(c8y.get.call_args.kwargs["params"])
    assert params["agentId"] == "A"
    assert params["deviceId"] == "D"
    assert params["bulkOperationId"] == "B"
    assert params["status"] == "PENDING"


async def test_select_fragment_param():
    """Verify that the fragment param maps to fragmentType."""
    c8y = MagicMock()
    c8y.get = AsyncMock(return_value={"operations": [], "statistics": {"totalPages": 1}})

    api = Operations(c8y)
    _ = [r async for r in api.select(fragment="c8y_Command", page_number=1)]

    params = dict(c8y.get.call_args.kwargs["params"])
    assert params["fragmentType"] == "c8y_Command"
    assert "fragment" not in params


async def test_select_expression_overrides_filters():
    """Verify that expression overrides all other filters."""
    c8y = MagicMock()
    c8y.get = AsyncMock(return_value={"operations": [], "statistics": {"totalPages": 1}})

    api = Operations(c8y)
    _ = [r async for r in api.select(expression="status=PENDING", device_id="ignored", page_number=1)]

    call_url = c8y.get.call_args.args[0]
    assert "status=PENDING" in call_url
    # no params tuple when expression is used
    assert "params" not in c8y.get.call_args.kwargs


async def test_select_date_params():
    """Verify that date parameters are forwarded."""
    c8y = MagicMock()
    c8y.get = AsyncMock(return_value={"operations": [], "statistics": {"totalPages": 1}})

    api = Operations(c8y)
    _ = [r async for r in api.select(date_to="2021-12-31", page_number=1)]

    params = dict(c8y.get.call_args.kwargs["params"])
    assert "dateTo" in params


async def test_select_min_max_age():
    """Verify that min/max age are converted to date params."""
    from datetime import timedelta
    c8y = MagicMock()
    c8y.get = AsyncMock(return_value={"operations": [], "statistics": {"totalPages": 1}})

    api = Operations(c8y)
    _ = [r async for r in api.select(min_age=timedelta(days=3), max_age=timedelta(weeks=1), page_number=1)]

    params = dict(c8y.get.call_args.kwargs["params"])
    assert "dateFrom" in params
    assert "dateTo" in params


async def test_delete_by_params():
    """Verify that delete_by forwards parameters to the HTTP delete call."""
    c8y = MagicMock()
    c8y.delete = AsyncMock()

    api = Operations(c8y)
    await api.delete_by(device_id="D", status=OperationStatus.FAILED)

    params = dict(c8y.delete.call_args.kwargs["params"])
    assert params["deviceId"] == "D"
    assert params["status"] == "FAILED"


async def test_get_last(operation_json):
    """Verify that get_last returns a single Operation or None."""
    c8y = MagicMock()
    c8y.get = AsyncMock(return_value={"operations": [operation_json], "statistics": {"totalPages": 1}})

    result = await Operations(c8y).get_last(device_id="123456")

    assert isinstance(result, Operation)
    assert result.id == operation_json["id"]


async def test_send_to(operation_json):
    """Verify that send_to creates one operation per device and returns their IDs."""
    c8y = MagicMock()
    c8y.post = AsyncMock(side_effect=[{"id": "a"}, {"id": "b"}])

    ids = await Operations(c8y).send_to(operation_json, *[Device.from_json({"id": d}) for d in ("1", "2")])

    assert ids == ["a", "b"]
    calls = c8y.post.call_args_list
    assert [c.kwargs["json"]["deviceId"] for c in calls] == ["1", "2"]
    # server-side fields are not copied, the response body is requested
    assert all(c.kwargs["json"].keys() == {"deviceId", "description", "c8y_Command"} for c in calls)
    assert all(c.kwargs["accept"] == MimeType.OPERATION for c in calls)


async def test_operation_send_to(operation_json):
    """Verify that Operation.send_to delegates to the API and returns the created IDs."""
    c8y = MagicMock()
    c8y.post = AsyncMock(side_effect=[{"id": "a"}, {"id": "b"}])

    ids = await Operation.from_json(operation_json, c8y=c8y).send_to("1", "2")

    assert ids == ["a", "b"]


@pytest.mark.parametrize("reason, expected", [
    ("Bad!", {"status": "FAILED", "failureReason": "Bad!"}),
    (None, {"status": "FAILED"}),
])
async def test_cancel(reason, expected):
    """Verify that Operations.cancel sets all given operations (IDs or objects) to FAILED."""
    c8y = MagicMock()
    c8y.put = AsyncMock(return_value={})

    await Operations(c8y).cancel("1", Operation.from_json({"id": "2"}), reason=reason)

    calls = c8y.put.call_args_list
    assert [c.args[0] for c in calls] == ["devicecontrol/operations/1", "devicecontrol/operations/2"]
    assert all(c.kwargs["json"] == expected for c in calls)


@pytest.mark.parametrize("reason, expected", [
    ("Bad!", {"status": "FAILED", "failureReason": "Bad!"}),
    (None, {"status": "FAILED"}),
])
async def test_operation_cancel(operation_json, reason, expected):
    """Verify that Operation.cancel only sends status/reason and updates the instance."""
    c8y = MagicMock()
    c8y.put = AsyncMock(return_value={**operation_json, **expected})
    op = Operation.from_json(operation_json, c8y=c8y)
    op.description = "staged, not sent"

    result = await op.cancel(reason)

    assert result is op
    assert op.status == OperationStatus.FAILED
    c8y.put.assert_awaited_once()
    assert c8y.put.call_args.args[0] == f"devicecontrol/operations/{operation_json['id']}"
    assert c8y.put.call_args.kwargs["json"] == expected


async def test_operation_apply_to(operation_json):
    """Verify that Operation.apply_to sends only the staged changes to the
    other operation and returns the updated object."""
    c8y = MagicMock()
    c8y.put = AsyncMock(return_value={**operation_json, "id": "99", "status": "EXECUTING"})
    op = Operation.from_json(operation_json, c8y=c8y)
    op.status = OperationStatus.EXECUTING

    result = await op.apply_to("99")

    assert isinstance(result, Operation)
    assert result.id == "99"
    assert c8y.put.call_args.args[0] == "devicecontrol/operations/99"
    assert c8y.put.call_args.kwargs["json"] == {"status": "EXECUTING"}
