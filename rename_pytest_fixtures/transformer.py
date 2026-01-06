import logging

import libcst as cst

logger = logging.getLogger(__name__)


class Transformer(cst.CSTTransformer):
    def __init__(self):
        super().__init__()
        # Mapping of old fixture names to new fixture names
        self.fixture_renames: dict[str, str] = {}

    def _is_pytest_fixture(self, node: cst.FunctionDef) -> bool:
        """Check if a function is decorated with @pytest.fixture."""
        for decorator in node.decorators:
            if isinstance(decorator.decorator, cst.Name):
                # Handle @fixture
                if decorator.decorator.value == "fixture":
                    return True
            elif isinstance(decorator.decorator, cst.Attribute):
                # Handle @pytest.fixture
                attr = decorator.decorator
                if isinstance(attr.value, cst.Name) and attr.value.value == "pytest":
                    if attr.attr.value == "fixture":
                        return True
            elif isinstance(decorator.decorator, cst.Call):
                # Handle @pytest.fixture() or @pytest.fixture(scope="...")
                func = decorator.decorator.func
                if isinstance(func, cst.Name) and func.value == "fixture":
                    return True
                elif isinstance(func, cst.Attribute):
                    if isinstance(func.value, cst.Name) and func.value.value == "pytest":
                        if func.attr.value == "fixture":
                            return True
        return False

    def _generate_new_name(self, old_name: str) -> str:
        """Generate new fixture name by removing test_ prefix and adding _fixture suffix."""
        if old_name.startswith("test_"):
            base_name = old_name[5:]  # Remove "test_" prefix
            return f"{base_name}_fixture"
        return old_name

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool:
        """Collect fixtures that need to be renamed."""
        if self._is_pytest_fixture(node):
            old_name = node.name.value
            if old_name.startswith("test_"):
                new_name = self._generate_new_name(old_name)
                self.fixture_renames[old_name] = new_name
                logger.info(f"Found fixture to rename: {old_name} -> {new_name}")
        return True  # Continue visiting children

    def leave_FunctionDef(self, original_node: cst.FunctionDef, updated_node: cst.FunctionDef) -> cst.FunctionDef:
        """Rename fixture definitions and update parameters that reference renamed fixtures."""
        # Rename the fixture definition itself if needed
        old_name = updated_node.name.value
        if old_name in self.fixture_renames:
            new_name = self.fixture_renames[old_name]
            updated_node = updated_node.with_changes(name=cst.Name(value=new_name))

        # Update parameters that reference renamed fixtures
        updated_params = self._update_parameters(updated_node.params)
        if updated_params != updated_node.params:
            updated_node = updated_node.with_changes(params=updated_params)

        return updated_node

    def _update_parameters(self, params: cst.Parameters) -> cst.Parameters:
        """Update parameter names that match renamed fixtures."""
        # Update regular parameters
        updated_params = []
        for param in params.params:
            param_name = param.name.value
            if param_name in self.fixture_renames:
                new_param_name = self.fixture_renames[param_name]
                updated_param = param.with_changes(name=cst.Name(value=new_param_name))
                updated_params.append(updated_param)
            else:
                updated_params.append(param)

        return params.with_changes(params=updated_params)

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        """Update variable references that match renamed fixtures."""
        name = updated_node.value
        if name in self.fixture_renames:
            new_name = self.fixture_renames[name]
            return updated_node.with_changes(value=new_name)
        return updated_node
