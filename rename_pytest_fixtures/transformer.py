import libcst as cst


class Transformer(cst.CSTTransformer):
    def __init__(self):
        super().__init__()
        self.fixture_renames: dict[str, str] = {}

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool:
        """Collect fixtures that need to be renamed."""
        if is_pytest_fixture(node) and should_rename(node):
            old_name = node.name.value
            self.fixture_renames[old_name] = generate_new_name(old_name)
        return True  # Continue visiting children

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        """Update variable references that match renamed fixtures."""
        name = updated_node.value
        if name in self.fixture_renames:
            new_name = self.fixture_renames[name]
            return updated_node.with_changes(value=new_name)
        return updated_node


def is_pytest_fixture(node: cst.FunctionDef) -> bool:
    """Check if a function is decorated with @pytest.fixture."""
    for decorator in node.decorators:
        match decorator.decorator:
            # Handle @fixture
            case cst.Name(value="fixture"):
                return True
            # Handle @pytest.fixture
            case cst.Attribute(value=cst.Name(value="pytest"), attr=cst.Name(value="fixture")):
                return True
            # Handle @fixture() or @fixture(scope="...")
            case cst.Call(func=cst.Name(value="fixture")):
                return True
            # Handle @pytest.fixture() or @pytest.fixture(scope="...")
            case cst.Call(func=cst.Attribute(value=cst.Name(value="pytest"), attr=cst.Name(value="fixture"))):
                return True
    return False


def generate_new_name(old_name: str) -> str:
    """Generate new fixture name by removing test_ prefix and adding _fixture suffix."""
    if old_name.startswith("test_"):
        base_name = old_name.removeprefix("test_")
        return f"{base_name}_fixture"
    return old_name


def should_rename(node: cst.FunctionDef) -> bool:
    return node.name.value.startswith("test_")
