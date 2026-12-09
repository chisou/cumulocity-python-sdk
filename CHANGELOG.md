# Changelog

* Fixed: `Alarm.apply_to` did not return the updated object.

* Added: Operation.apply_to, Operations.apply_to, Operation.cancel and Operations.cancel. 

* The `apply_to` function on `Alarms`, `Events` and `Operations` optionally accept objects as targets. The object ID
  is derived from the object.

* Bulk operations with workers now use a proper worker pool instead of fixed batches to optimize throughput for large
  batches. Previously, stalled requests would block an entire batch of parallel calls.      

* Improved the `SubscriptionListener`'s resilience; errors no longer end the polling loop. 

* The `sent_to` function in the `Operation` model class now returns the database ID of the created Operation objects.
  As operations as asynchronous by nature they are usually monitored after creation which become a lot easier with
  this change. Also added the same function to the `Operations` class for completeness.

* All batch functions that accept both objects or just ID now support mixing them.

* `Measurements.create` accepts a new `batch_size` parameter. If set, measurements are submitted in bulk, i.e. multiple
  measurements per request, which is considerably faster. It still works completely asynchronous, i.e. no result is
  returned. To support results, `Measurements.create_bulk` was added to explicitly submit bulks and receive results.

* _Beta_: `BatchError` has a new `contexts` attribute which provides context information for each wrapped error
  (parallel to `errors`), e.g. the objects of a failed bulk request, so that they can be retried. Marked as _beta_,
  i.e. the content of the contexts may change in minor releases.


## Version 4.0.0

* Forked from _Cumulocity Python API_ (`c8y_api`), version 3.7.2

  The SDK is now built on _asynchronous I/O_ and oriented towards a _better developer experience_ over strict
  mirroring of the Cumulocity REST API (see below for details).

### Features

* Migrated the entire library to `asyncio` using highly optimized `httpio` and `orjson` libraries under the hood
  resulting in a significant throughput and performance boost.

* Changed the design philosophy, putting developer experience first rather than building a strict REST mirror. All
  endpoints are still provided, but auxiliary parameters and convenience functions are now directly woven into the
  respective API classes for better discoverability.

* All model objects are now fully based on and compatible to the actual JSON data. The pure JSON representation is 
  available via the commonly available `json` property. Key fields (like `id`, or `creation_date`) are still promoted
  as class attributes, all other fragments can be read using the universal `get` function and `[]` operator.

* Added `workers` parameter to most query-like functions (`select`, `get_all`, `delete_by`, ...) and bulk operations
  (`create`, `update`, `apply_to`, `delete`, ...) to automatically perform the activities unordered and in parallel.

* Created a new `get_client` function in `pyc8y` to obtain a client intended for interactive sessions (e.g. using 
  Jupyter). It supports standard Cumulocity session environment variables and a global pretty-printing logging handler. 

* Added a `max_concurrent` parameter to `SimpleCumulocityApp` and `MultiTenantCumulocityApp` as well as `get_client`
  to automatically limit the number of concurrent REST queries across all coroutines.

* Added the `expression` parameter to all query-like functions (`select`, `get_all`, `delete_by`, ...) for consistency. 

* Added `send_to` function to Operations API to send an operation to a collection of devices for increased developer
  experience.
 
* Added auxiliary functions `resolve_type`, to heuristically determine the key fragment of an operation, and 
  `get_status_changes`, to obtain the operation's status changes from its delivery log, to the Operation model class.

* Added functions `get_tenant_options` and `get_current_tenant_options` to Applications API.

* Added functions `select_for` and `get_all_for` to the AuditRecords API to read records for a particular database
  object for better developer experience.
  
* Added support for the tenant statistics API.

* Added support for the trusted certificates API.

* Added best-effort convenience methods (`skim_latest` on `Measurements`, `Events`, `Operations`) that scan a bounded
  window of items and return the latest item per type. They are intended for quick, interactive exploration and not
  guaranteed to be complete.

### Breaking changes

#### Major changes

* The `c8y_api` and `c8y_tk` modules have been merged into a single `pyc8y` module which integrates pure API calls
  with auxiliary functionality in a single, sound SDK design. The project name was changed to _Cumulocity Python SDK_
  accordingly. The PyPI entry was changed to `pyc8y`.

* The somewhat magic _dot notation_ access (`object.fragment.field`) has been removed to reduce complexity and increase
  transparency. Custom fields and fragments can only be addressed using the index operator `[]` or the `get` function.
  Both support  dot/path notation within (`object.get("fragment.field")` or `object["fragment.field"]`). The `get`
  functions allows the definition of a proper default value whereas the `[]` index  operator will raise a `KeyError`
  if any part of the specified path is not available.

* Immutable lists. In any object read from Cumulocity lists/arrays are _considered_ immutable. To extend a list it 
  needs to be overwritten. This is in conformance with Cumulocity's data model in which an attribute cannot be altered
  but only overwritten with the new value resp. structure.

* Side effects of model operations. The object-oriented `create`, `update`, `apply`, and `reload` functions on
  `CumulocityObject` model classes now implicitly update `self` to reflect the changes made - basically `self` is 
  reset to the JSON response making `obj = obj.create()` (previous style) and `obj.create()` are now equivalent
  operations. This behavior feels more natural in the OOP model. For the legitimate reason to _not_ change `self`
  all operations feature a `copy` parameter which leave `self` as-is and return a fresh instance based on the JSON
  response.

* The module now being exclusively async, the `AsyncListener` and `AsyncQueueListener` have been renamed to `Listener`
  and `QueueListener`. The synchronous variants have been dropped.

* The `get_file` REST function now returns a tuple of content bytes and filename (string). The Binary API (`read_file`)
  and Events API (`download_attachment`) have been updated accordingly.

* The `GlobalRole` class has been renamed to `UserGroup` to match the REST API naming.  TODO: global_roles API alias?
  Likewise, the `permission_ids` property has been renamed to `role_ids`. `add_permissions` to `assign_roles` etc. 

* The `level` attribute in the `Permission` class has been renamed to `permission` to match the JSON structure.

* Inventory role assignments are not part of the `Users` class, moved from `InventoryRoles` because the API logically
  belongs to users and role assignments cannot be created without a user reference. 

* The `SubscriptionListener` listener implementation has been promoted to a standard component. It has been simplified
  and converted to run async callbacks. It can be created from `MultiTenantCumulocityApp` using the `create_listener`
  function. 

* The `Percentage` helper class was renamed to `Percent`. While at it, multiple builder _functions_ have been defined,
  e.g. `percent`, `meters`, and alike.

* The nested constants classes like `Alarm.Status`, `Alarm.Severity`, `Operation.Status` etc. have been promoted to 
  top-level classes `AlarmStatus`, `AlarmSeverity`, `OperationStatus`, respectively. 

#### Minor changes

* All ID are now required to be `string`s. Integers are no longer supported.

* Default page size is now a reasonable 100 throughout the SDK. Also, a default limit of 5 is applied to ease use in
  interactive ("quick grab") scenarios. Be sure to define proper limits and page sizes in production use.

* Object-oriented `update` and `reload` now automatically update the `self` object as well. They feature a new `copy`
  parameter to return a new instance and leave self as-is if needed.
 
* Cumulocity objects featuring a last updated date: The Python attributes were renamed to 
  `update_time`/`update_datetime` (previously `updated_time`/`updated_datetime`).

* Throughout the SDK additional parameters to the constructors (`__init__`) and query-like functions (`select`,
  `get_all`, `count`, etc.) now need to be named to enforce a better coding style and forward compatibility.  

* The `Identity` classes' `create` and `delete` functions now also allow bulk creation/deletion to stay conform to the
  rest of the model classes. Direct creation and deletion of an individual external ID therefor now requires named
  parameters.

* Auxiliary enumerations have been moved to be top-level classes and have been renamed accordingly: 
  - `Operation.Status` to `OperationStatus` 
  - `BulkOperation.Status` to `BulkStatus`, `BulkOperation.GeneralStatus` to `GeneralBulkStatus` 

* In the tenant options API, functions `TenantOptions.delete_by` and `TenantOptions.update_by` are discontinued. Use
  functions `delete` and `update_values` instead. The `get_all_mapped` function was optimized and replaced by function
  `get_values`. 

## Version 3.7.2

* Switched to MkDocs for documentation.
* Fixed [Issue #91](https://github.com/Cumulocity-IoT/cumulocity-python-api/issues/91) 
* Fixed [issue #92](https://github.com/Cumulocity-IoT/cumulocity-python-api/issues/92)

## Version 3.7.1

* Adding `clear_tenant_cache` function to `MultiTenantCumulocityApp` to explicitly wipe unsubscribed tenants.
* Fixed [Issue #87](https://github.com/Cumulocity-IoT/cumulocity-python-api/issues/87)

## Version 3.7.0

* Adding `aggregation_function` and `aggregation_interval` parameters to the `Measurements.get_series` function
  to support the latest series aggregation features as described in the
  [Cumulocity OpenAPI Documentation](https://cumulocity.com/api/core/#operation/getMeasurementSeriesResource).

## Version 3.6.0

* Fixed a bug in `get_count` for when _no_ additional filter parameter was provided.
* Switching to `withTotalElements` instead of `withTotalPages` in `get_count` implementations.
* Adding `select`, `get_all` and `get_count` functions to Binaries API and Operations API.
* Adding `c8y_tk.analytics.parallel` module and `ParallelExecutor` class which can be used to reduce I/O wait
  time through concurrent API requests and asynchronous result collection.

## Version 3.5.1

* Fixing imports for situations where client-side filtering libraries are not imported. The library supports
  optional dependncy definitions: `c8y_api[filters]` to support all available filters, `c8y_api[pydf]`,
  `c8y_api[jmespath]`, and `c8y_api[jsonpath]` to support PyDF, JMESPath or JSONPath accordingly.
* Harmonizing page size and limit - the page size of a query should never exceed a given limit (as this would 
  be pointless). This feature also allows just specifying the limit for a query, the page size will
  automatically be adjusted.

## Version 3.5.0

* Added client-side filtering to many of the standard API (wherever sensibly applicable); These APIs `select`
  and `get_all` functions now feature optional `include` and `exclude` parameters which can be used to filter 
  the results before being wrapped into Python objects; Added multiple matchers including a JSONPath matcher
  a JMESPath matcher and a PyDF (Python Display Filter) matcher with PyDF as default.

## Version 3.4.0

* Added `QueueListener` and `AsyncQueueListener` classes to the Notification 2.0 toolkit. These pre-defined
  listener implementation append new notifications to standard queues that can be monitored/listened to which 
  makes Notification 2.0 solutions even simpler to implement.
* Updated and rewrote Notification 2.0 listener implementation. Added additional parameters for more control: 
  `consumer_name`, `shared`, `auto_ack` and `auto_unsubscribe`. Added `unsubscribe` function for removing
  subscribers on demand. Both `AsyncListener` and `Listener` now provide consistent `start`/`stop` functions
  which take care of coroutine and thread creation. The `listen ` function can still be invoked directly if
  necessary. 

## Version 3.3.0

* Added `get_by` function to inventory API to return a single object by query.
* Added `CumulocityApp` class to module `c8y_tk.app` which allows working with Cumulocity interactively, e.g. in a
  Jupyther notebook. It will deal with environment variables just like the other connection helpers but will also
  ask interactively for missing info, e.g. a second factor with 2FA. It also integrates well with the
  [c8y-go-cli](https://goc8ycli.netlify.app/) tool.
* Added `c8y_tk.app` packages with `SubscriptionListener` class to ease development of multi_tenant microservices
  which need to act on all subscribed tenants or on added/removed subscriptions alike.
* Adding debug logs to base API as default urllib3 logs are not helpful for our purpose.
* Single and multi tenant applications now automatically set the `application_key` property from the standard
  `APPLICATION_KEY` environment variable. 
* Added `get_count` function to `Operations` API.
* Added `as_values` parameter to `get_all` and `select` functions of the Inventory, DeviceInventory,
  DeviceGroupInventory, Events, Alarms, Users, Operations, and AuditRecords API.
* Added code coverage reporting to `test` target for _invoke_.
* Updated `as_tuple` for  complex objects as well as the `as_values` parameter for `select`
  and `get_all` functions to work with strings or 2-tuples. The use of a dictionary
  was removed as dictionaries don't define an order.
* Added `as_values` parameter to the Measurements API `select` and `get_all` functions.
* Adding `c8y_tk.analytics` package with `to_numpy`, `to_series` and `to_data_frame` functions to
  ease incorporating Cumulocity data into standard analytics pipelines.
  
## Version 3.2.1

* Some essential fixes and improvements for dealing with measurements and series.

## Version 3.2

* Added a `as_tuple` function to all complex objects which can be used to extract multiple nested values 
  as a tuple using path-like expressions (complementing the generic `get` function). 
* Added `as_tuples` parameter to `select` and `get_all` functions in all inventory API as well
  as Events and Alarms API. This parameter can be used to directly extract specific values from
  the results instead of parsing the JSON. 
* Added `reload` function to inventory object classes
* Added `delete_tree` function to inventory object classes, implicitly using `cascade` or
  `forceCascade` parameters depending on the use case.
* Added `__repr__` function to relevant object classes.
* Removed redundant `util.py` file which impeded importing.

## Version 3.1.1

* Fixing project dependencies for older Python versions.

## Version 3.1

* Adding support for Python 3.7 as this is still widely used in the industry. New code can now safely used with
  Python 3.7 throughout Python 3.13. Added `invoke` task for docker-based tests with different Python versions.
* Greatly improved _dot notation_ access to all complex Cumulocity objects (Managed Objects, Events, Alarms,
  Operations, etc.) This now also supports mixed access, e.g. `obj.fragment[3].sub["name"]`.
* Publicly releasing a generic `get` function to complex objects which allows accessing a nested value without
  the need to check for null values, e.g. `obj.get('fragment.sub.name', default='N/A')`.

## Version 3

* Unified query behaviour of all API classes (introducing potentially breaking changes as the order of parameters needed to change).
* Added support for arbitrary expressions and kwargs on almost all select functions defined at the API classes, e.g. for Measurements, Events, Alarms, Inventory, etc. Using the expression parameter (always the first in all select-like functions that support it), an arbitrary query expression can be defined which will be forwarded to the REST API as-is. Using kwargs, additional maybe undocumented or deprecated parameters can be defined.
* Additional, undocumented select parameters will automatically be converted to Pascal case (e.g. my_undocumented_arg will be translated to myUndocumentedArg).
* Incorporated pull request to remove dependency on deprecated pkg_resources package (thanks @reubenmiller).
* Incorporated pull request to support context handlers.
* Many additional unit tests and integration tests.
* Fixed issue [#63](https://github.com/Cumulocity-IoT/cumulocity-python-api/issues/63) (tenant option select function did not filter categories correctly).


## Version 2.1

* Added support for processing mode on all API base classes
* Added support for Cookie-based auth on OAI-only tenants
* Added latest extensions for Notification 2.0 API including `count` function.
* Switch to Python version 3.10


## Version 2.0

* Added Changes support to the Audit API.
* Fixed Issue #53 "KeyError when retrieving 'bulkOperation'"; bulk operations JSON is somewhat _non-standard_ as 
  the root element is not named like the corresponding REST resource.
* Added proper support for the CurrentUser API; this is a breaking change as some functions moved from the User API
  to the CurrentUser API (the correct place).
* Added support for 2FA at user level; TFA/TOTP can be enabled for individual users. Parts of this functionality,
  e.g. getting the TOTP secret are only available at the CurrentUser level
* Adding traditional date filter parameter names (date_from and date_to in addition to before/after) to Events 
  and Alarms API. 


## Version 1.10

* The `select` and `get_all` functions now feature an `expression` parameter which allows to directly specify the entire REST API filtering expression.
* Fixed, unified and streamlined the behavior or the `query` parameter within all `select` and `get_all` functions.
* The `apply_to` functions now allow to specify the to-be-applied changes directly in JSON. 
* Various tiny code and documentation improvements.
* Updated GitHub Actions to latest Node versions.
* Fixed build dependencies.


## Version 1.9.2

* Testing code improvements.
* Added support for signed, shared and non-persistent Notification 2.0 subscriptions and tokens (Thanks @wilbersl!)
* Fixed audit record parsing.
* Various code and documentation improvements.
* Added support for token-based authentication for interactive sessions.
* Added page_number parameter to inventory queries to be able to pull a specific page.
* Added get_count functions to inventory to estimate expected number of results.
* Added get_subscribers function MultiTenantCumulocityApp.


## Version 1.9.1

* Minor improvements and fixes.
* Added possibility to pull a specific result page to all `select` and `get_all` functions.


## Version 1.9.0

* Added support for inventory endpoints `/availability`, `/supportedMeasurements` and `/supportedSeries`.

* Added `Units` class to support explicit modelling of measurement fragments.

* Added support for the Current Application API (current application settings, current application subscriptions).

* Added test fixture (`app_factory`)to `conftest.py` to register (and automatically unregister) a dedicated
  microservice application for advanced integration testing. 

* Making websocket ping interval explicit and updating it to 60 seconds by default.


## Version 1.8.2

* Bumped flask from 2.2.2 to 2.3.2 (vulnerability)

  Bumped python-dateutil from 2.8.1 to 2.8.2 (pandas requirement)

* Added `is_tls` property to `CumulocityRestApi` class;

  fixed secure protocol handling for Notification2 websocket connections.

* Microservice build support improvements.


## Version 1.8.1

* Fixed series value collection for incomplete series.


## Version 1.8

* Adding support for measurement series queries.

## Version 1.7

* Adding support for the Audit API.

* Added support for event attachment handling.

* Adding support for bulk operations.

## Version 1.6.1

* Adding `c8y_tk` namespace to distribution.
 
## Version 1.6

* Added API support for Notification 2.0 subscriptions and tokens.
 
* Added new package c8y_tk for additional features.
 
* Added synchronous and asynchronous Notification 2.0 websocket listener,
  Added two (async/sync) Notification 2.0 samples.

## Version 1.5

* Improved Applications API.

* Added microservice utilities for easier testing of provided samples.

* Added Tenant Options API support.

## Version 1.4

* Fixed https://github.com/SoftwareAG/cumulocity-python-api/issues/25
  The SimpleTenantApp did not include the tenant ID into the username which is not supported 
  by all Cumulocity instances.

* Adding class _QueryUtil, bundling query encoding related functionality.

* Added tests for special character parsing.

* Fixed handling and documentation of inventory API for querying by name. 
  Added query parameter for specification of custom queries.

* Reverted changes in ComplexObject - a ComplexObject is not a dictionary-like class, it only   
  supports some dictionary-like access functions. But, for instance, updating a ComplexObject
  is very different from updating a dictionary. Hence, it no longer inherits MutableMapping.

## Version 1.3.2

### Changed

* Obfuscated internal properties in _DictWrapper which blocked standard dictionary behavior. 
  Code cleanup.

* ComplexObject & _DictMapping now both inherit MutableMapping (Thanks Sam!).

* The base API now ignores trailing slashes gracefully.


## Version 1.3.1

### Changed

* Switched to version 2.4.0 of PyJWT as recommended by https://nvd.nist.gov/vuln/detail/CVE-2022-29217 


## Version 1.3

### Changed

* All objects with fragments can now be converted to Pandas Series (Thanks Sam!).

### Added 

* Added support for operations (Thanks Alex!).

* Added support for lastUpdated field in alarms and events.


## Version 1.2

### Changed

* Changed behavior of Events and Alarms API. Previously, an undefined event/alarm time was set to the current datetime 
  when invoking the `.create` function on the object. This was handy but inconsistent to the REST API behavior and
  therefore removed. Instead, the constructor can now be invoked with `time='now'` as a shorthand. The `time` field
  is never set to a default value automatically.

* Added `samples` folder to linting task.

* Added device agent registration sample (Thanks Nick!).


## Version 1.1.1

### Added

* Added Multi-Tenant sample script (`samples/multi_tenant_app.py`).

* Added task `build-ms` task and corresponding script files to generate Cumulocity microservices from sample scripts.

### Fixes

* Fixed authentication (username must include tenant ID) for subscribed tenants in multi-tenant scenarios. 

* Fixed pylint dependency in `requirements.txt`.

* Added `cachetools` to library dependencies in `setup.cfg`.


## Version 1.1

### Notes

* _Warning_, this release is a breaking change as it introduces an `auth` parameter to the API base classes,
  `CumulocityRestAPI` and `CumulocityAPI`. This parameter should be the new standard to use (instead of just
  username and password).

* _Warning_, this release replaces the 'all-purpose' class `CumulocityApp` with specialized versions for multi-tenant
  (`MultiTenantCumulocityApp`) and single tenant (`SimpleCumulocityApp`) environments.

### Added

* Added `_util.py` file to hold all cross-class auxiliary functionality.

* Added `_auth.py` file to hold all cross-class authentication functionality. Moved corresponding code from file
  `app.__init__.py` to the `AuthUtil` class.
 
* Added `_jwt.py` with `JWT` class which encapsulates JWT handling for the libraries purpose. This is _not_ a full
  JWT implementation. 

* Added `HTMLBearerAuth` class which encapsulates Cumulocity's JWT token-based authentication mechanism. 
 
* Added token-based authentication support. All API classes now can be initialized with an AuthBase parameter which
  would allow all kinds of authentication mechanisms. As of now, `HTTPbasicAuth` and `HTTPBearerAuth` is supported.

* Added caching with TTL/Max Size strategies to `MultiTenantCumulocityApp` and `SimpleCumulocityApp`.

* Added samples: `user_sessions.py` illustrating how user sessions can be obtained and `simple_tenant_app.py` 
  illustrating how the `SimpleCumulocityApp` class is used.

* Added requirements: `cachetools` (for caching), `inputtimeout` and `flask` (for samples).

### Changed

* Fixed file opening in `post_file` function in `_base_api.py` to avoid files already being closed when posting.

* Removed class `CumulocityApp` as it was too generic and hard to use. Replaces with classes `SimpleCumulocityApp`
  which behaves pretty much identical and `MultiTenantCumulocityApp` which behances more like a factory.


## Version 1.0.2

### Changed

* Added this changelog :-)

* Fixed [Issue #7](https://github.com/SoftwareAG/cumulocity-python-api/issues/7):
  Improved caching and user experience when creating CumulocityApp instances. Added unit tests.

* Added possibility to resolve the tenant ID from authorization headers (both `Basic` and `Bearer`).


## Version 1.0.1

### Changed

* The cumulocity-pyton-api library is now available on [PyPI](https://pypi.org) under the name `c8y_api` (see https://pypi.org/project/c8y-api/) 
* Updated README to reflect installation from PyPI 


## Version 1.0

Major refactoring of beta version:
* Unified user experience
* Complete documentation
* Performance improvements
* Introduced `CumulocityApp` to avoid mix-up with `CumulocityApi`
* Complete unit tests
* Structured integration tests
* Removed samples (sorry, need to be re-organized)
