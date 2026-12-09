# Copyright (c) 2026 Christoph Souris

import asyncio

from pyc8y.client import CumulocityClient
from pyc8y.model.managed_object import Device
from pyc8y.model.operation import Operation, OperationStatus

from util.testing_util import create_random_name


async def test_CRUD(live_c8y: CumulocityClient, session_device: Device):  # noqa (case)
    """Verify that basic creation, lookup and update of Operations works as expected."""

    name = create_random_name()

    # (1) create operation
    operation = await Operation(
        live_c8y,
        device_id=session_device.id,
        description=f"Description {name}",
        c8y_Command={"text": "Command text"},
    ).create()

    # -> operation should have been created and in PENDING state
    operations = await live_c8y.operations.get_all(device_id=session_device.id, status=OperationStatus.PENDING)
    assert len(operations) == 1
    assert operations[0].id == operation.id

    # -> same result with get_last
    operation2 = await live_c8y.operations.get_last(device_id=session_device.id, status=OperationStatus.PENDING)
    assert operation2.id == operation.id

    # (2) update operation
    operation.status = OperationStatus.EXECUTING
    operation.description = "New description"
    operation["c8y_Command"] = {"text": "Updated command text"}
    operation["c8y_CustomCommand"] = {"value": "good"}
    await operation.update()

    # -> all fields have been updated in Cumulocity
    operation2 = await live_c8y.operations.get(operation.id)
    assert operation2.status == operation.status
    assert operation2.description == operation.description
    assert operation2["c8y_Command.text"] == operation["c8y_Command.text"]
    assert operation2["c8y_CustomCommand.value"] == operation["c8y_CustomCommand.value"]

    # (3) cancel operation
    await operation.cancel("Cancellation reason")
    assert operation.status == OperationStatus.FAILED
    assert operation["failureReason"] == "Cancellation reason"

    # (4) delete operation
    await live_c8y.operations.delete_by(device_id=session_device.id)

    # -> cannot be found anymore
    assert not await live_c8y.operations.get_all(device_id=session_device.id)


async def test_get_last(live_c8y: CumulocityClient, session_device: Device):
    """Verify that get_last returns the most recently created matching operation."""
    name = create_random_name()
    operations = await asyncio.gather(*[
        Operation(
            live_c8y,
            device_id=session_device.id,
            description=f"{name}_{i}",
            c8y_Command={"text": "Command text"},
        ).create()
        for i in range(3)
    ])

    try:
        await asyncio.sleep(0.1)
        last = await live_c8y.operations.get_last(device_id=session_device.id, status=OperationStatus.PENDING)
        assert last is not None
        assert last.id == operations[-1].id
    finally:
        await live_c8y.operations.delete_by(device_id=session_device.id)


async def test_skim_latest(live_c8y: CumulocityClient, session_device: Device):
    """Verify that skim_latest returns the latest operation of each resolved type."""
    n = 2
    fragments = {
        "c8y_Command": {"text": "Command text"},
        "c8y_Firmware": {"url": "-"}
    }
    operations = [
        await Operation(live_c8y, device_id=session_device.id, description=f"{k}_{i}", **{k: v}).create()
        for k, v in fragments.items()
        for i in range(1, n+1)
    ]

    try:
        skim = await live_c8y.operations.skim_latest(device_id=session_device.id, status=OperationStatus.PENDING)
        # -> one of each type
        assert set(skim.keys()) == set(fragments)
        # -> always the latest
        #    fragments are grouped by type, so we take every nth starting at n-1
        assert {x.id for x in skim.values()} == {x.id for x in operations[n-1::n]}
    finally:
        await live_c8y.operations.delete_by(device_id=session_device.id)


async def test_get(live_c8y: CumulocityClient, session_device: Device):
    """Verify that query-like retrieval works as expected."""

    # (1) create operations
    operations = list(await asyncio.gather(*[
        Operation(
            live_c8y,
            device_id=session_device.id,
            description=f"Description {i}",
            c8y_Command={"text": "Command text"},
        ).create()
        for i in range(5)
    ]))

    try:
        # (2) all should have been created and in PENDING state
        result = await live_c8y.operations.get_all(device_id=session_device.id, status=OperationStatus.PENDING)
        assert len(result) == 5
        assert all(o.device_id == session_device.id for o in result)

        # (3) get last
        result = await live_c8y.operations.get_last(device_id=session_device.id)
        assert isinstance(result, Operation)
        assert result.device_id == session_device.id

        # (4) retrieving subsets
        operations[0].status = OperationStatus.EXECUTING
        operations[1].status = OperationStatus.EXECUTING
        await asyncio.gather(operations[0].update(), operations[1].update())

        result = await live_c8y.operations.get_all(device_id=session_device.id, status=OperationStatus.PENDING)
        assert len(result) == 3
        result = await live_c8y.operations.get_last(device_id=session_device.id, status=OperationStatus.PENDING)
        assert result.status == OperationStatus.PENDING
        assert result.device_id == session_device.id

        result = await live_c8y.operations.get_all(device_id=session_device.id, status=OperationStatus.EXECUTING)
        assert len(result) == 2
        result = await live_c8y.operations.get_last(device_id=session_device.id, status=OperationStatus.EXECUTING)
        assert result.status == OperationStatus.EXECUTING
        assert result.device_id == session_device.id

        # (5) deleting subsets
        await live_c8y.operations.delete_by(device_id=session_device.id, status=OperationStatus.EXECUTING)
        assert await live_c8y.operations.get_all(device_id=session_device.id, status=OperationStatus.EXECUTING) == []
        assert len(await live_c8y.operations.get_all(device_id=session_device.id, status=OperationStatus.PENDING)) == 3

        # (6) no match with get_last
        assert await live_c8y.operations.get_last(device_id=session_device.id, status=OperationStatus.EXECUTING) is None

    finally:
        await live_c8y.operations.delete_by(device_id=session_device.id)


async def test_send_to(live_c8y: CumulocityClient, session_device: Device, module_factory):
    """Verify that operations can be sent to multiple devices and that the created IDs are returned."""
    name = create_random_name()
    devices = [session_device] + [
        await module_factory(Device(live_c8y, type=name, name=f"{name}_{i}", com_cumulocity_model_Agent={}))
        for i in range(2)
    ]
    template = Operation(description=f"Description {name}", c8y_Command={"text": "Command text"})

    try:
        # (1) send to all devices, concurrently
        ids = await live_c8y.operations.send_to(template, *devices, workers=2)

        # -> one PENDING operation per device, IDs are in device order
        assert len(ids) == len(devices)
        operations = [await live_c8y.operations.get(i) for i in ids]
        assert [o.device_id for o in operations] == [d.id for d in devices]
        assert all(o.status == OperationStatus.PENDING for o in operations)
        assert all(o.description == template.description for o in operations)

        # (2) send via the operation itself
        template.c8y = live_c8y
        ids = await template.send_to(*devices[1:])

        # -> new operations for the requested devices only
        assert len(ids) == 2
        operations = [await live_c8y.operations.get(i) for i in ids]
        assert [o.device_id for o in operations] == [d.id for d in devices[1:]]
        assert len(await live_c8y.operations.get_all(device_id=devices[1].id)) == 2
        assert len(await live_c8y.operations.get_all(device_id=session_device.id)) == 1
    finally:
        for device in devices:
            await live_c8y.operations.delete_by(device_id=device.id)
