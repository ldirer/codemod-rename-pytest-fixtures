# Plan: libcst Transformer for Renaming Pytest Fixtures with "test_" Prefix

## Problem Statement

Recent pytest versions break when fixtures have names starting with the `test_` prefix, as pytest interprets them as test functions. We need to rename these fixtures and update all references to them.

## Transformation Requirements

Based on the test cases:

### Before:
```python
@pytest.fixture
def test_user():
    return {"name": "test"}

def test_function(test_user):
    assert test_user["name"] == "test"
```

### After:
```python
@pytest.fixture
def user_fixture():
    return {"name": "test"}

def test_function(user_fixture):
    assert user_fixture["name"] == "test"
```

## Transformation Algorithm

The transformer needs to perform two main tasks:

### 1. Identify and Rename Fixture Definitions

**Pattern to match:**
- Function definitions (`FunctionDef` nodes in libcst)
- Decorated with `@pytest.fixture` (check decorators)
- Function name starts with `test_`

**Naming strategy:**
- Remove the `test_` prefix from the fixture name
- Add `_fixture` suffix
- Example: `test_user` → `user_fixture`

### 2. Update All References to Renamed Fixtures

**Where fixtures are referenced:**
- Function parameters in test functions and other fixtures
- Potentially in function bodies (though less common, fixtures are typically only used as parameters)

**Approach:**
- Build a mapping of old fixture names → new fixture names during the first pass
- Update all function parameter names that match the old fixture names

## Implementation Strategy

### Two-Pass Approach

We'll need a **two-pass** transformation:

**Pass 1: Collection Pass**
- Visit all `FunctionDef` nodes
- Check if they are decorated with `@pytest.fixture`
- Check if the name starts with `test_`
- Build a dictionary mapping: `old_name` → `new_name`

**Pass 2: Transformation Pass**
- Rename fixture definitions found in Pass 1
- Update all function parameters that reference renamed fixtures

### Libcst Implementation Details

#### Data Structures
```python
class Transformer(cst.CSTTransformer):
    def __init__(self):
        super().__init__()
        self.fixture_renames: dict[str, str] = {}  # old_name -> new_name
```

#### Key Methods to Implement

1. **`visit_FunctionDef(self, node: cst.FunctionDef) -> bool`**
   - Check if function has `@pytest.fixture` decorator
   - If name starts with `test_`, add to `fixture_renames` mapping
   - Return `True` to continue visiting children

2. **`leave_FunctionDef(self, original_node: cst.FunctionDef, updated_node: cst.FunctionDef) -> cst.FunctionDef`**
   - If this function is in `fixture_renames`, rename it
   - Update parameters if any match renamed fixtures
   - Return the updated node

3. **Helper: `_is_pytest_fixture(self, node: cst.FunctionDef) -> bool`**
   - Check decorators to see if `@pytest.fixture` is present
   - Need to handle variations:
     - `@pytest.fixture`
     - `@pytest.fixture()`
     - `@pytest.fixture(scope="...")`
     - Potentially just `@fixture` if imported differently

4. **Helper: `_generate_new_name(self, old_name: str) -> str`**
   - Remove `test_` prefix
   - Add `_fixture` suffix
   - Example: `test_user` → `user_fixture`

5. **Helper: `_update_parameters(self, params: cst.Parameters) -> cst.Parameters`**
   - Iterate through all parameters
   - If parameter name is in `fixture_renames`, update it
   - Handle both regular parameters and `self` parameter in class methods

## Edge Cases to Consider

1. **Fixtures in test classes**: The transformation should work both at module level and inside test classes
2. **Multiple parameters**: Test functions can have multiple fixture parameters
3. **Decorator variations**: Handle `@pytest.fixture`, `@pytest.fixture()`, and potentially other forms
4. **Self parameter**: In class methods, skip the `self` parameter when updating
5. **Already well-named fixtures**: Don't transform fixtures that don't start with `test_`
6. **Fixture references in function body**: While rare, fixtures could be referenced in strings or other contexts - we'll focus on parameter renames first as that's the primary use case

## Test Coverage

Existing test cases:
- ✅ `basic`: Simple module-level fixture and reference
- ✅ `with_test_class`: Fixture inside a test class

Additional test cases to consider adding later:
- Multiple fixtures in the same file
- Fixture using another fixture
- Fixture with decorator arguments like `@pytest.fixture(scope="session")`

## Implementation Steps

1. Implement `_is_pytest_fixture()` helper to detect fixture decorators
2. Implement `_generate_new_name()` helper for name transformation
3. Implement `visit_FunctionDef()` to collect fixtures needing rename
4. Implement `leave_FunctionDef()` to:
   - Rename fixture definitions
   - Update function parameters
5. Test against existing test cases
6. Handle edge cases as needed

## Success Criteria

- All test cases in `tests/test_cases/` pass
- The transformer correctly:
  - Identifies fixtures with `test_` prefix
  - Renames them with appropriate suffix
  - Updates all parameter references
  - Preserves all other code structure and formatting
