import logging

import libcst as cst
import libcst.helpers
from libcst import Arg
from libcst import Attribute
from libcst import Call
from libcst import Expr
from libcst import FunctionDef
from libcst import Integer
from libcst import LeftParen
from libcst import Name
from libcst import RightParen
from libcst import matchers

from .helpers import with_added_imports

logger = logging.getLogger(__name__)

# matchers
session_call_matcher = matchers.Call(
    # don't match query(some_arg=..) to reduce false positives.
    func=matchers.Attribute(attr=(matchers.Name(value="query"))),
    args=[matchers.AtLeastN(matchers.Arg(keyword=None), n=1)],
)
session_call_matchers = [
    session_call_matcher,
    # matchers.Call(func=matchers.Attribute(attr=method_matcher)),
]

# don't match on `.delete("some string")` to reduce false positives
delete_call_matcher = matchers.Call(
    func=matchers.Attribute(attr=matchers.Name(value="delete")),
    args=[matchers.ZeroOrMore(matchers.Arg(keyword=matchers.Name()))],
)
# matchers.DoesNotMatch(matchers.Arg(value=matchers.SimpleString()))


filter_call_matcher = matchers.Attribute(value=session_call_matcher, attr=matchers.Name(value="filter"))
filter_generic_call_matcher = matchers.Attribute(attr=matchers.Name(value="filter"))


legacy_result_method_to_new = {
    "one": "scalar_one",
    "one_or_none": "scalar_one_or_none",
    # note this is a bit misleading: changing syntax won't be a simple 'replace' of the method.
    "all": "all",
    "first": "first",
    "get": "scalar_one_or_none",
    "count": "scalar_one",
}
legacy_result_matchers = {
    method_name: matchers.Call(
        func=matchers.Attribute(
            attr=matchers.Name(value=method_name),
            value=matchers.DoesNotMatch(
                matchers.OneOf(
                    # don't want func.count to match
                    matchers.Name(value="func"),
                    matchers.Name(value="functions"),
                    matchers.Call(
                        func=matchers.Attribute(
                            attr=matchers.OneOf(
                                matchers.Name(value="scalars"),
                                matchers.Name(value="execute"),
                                matchers.Name(value="unique"),
                            )
                        )
                    ),
                )
            ),
        )
    )
    for method_name in (legacy_result_method_to_new.keys())
}
# further restrict get matcher to avoid false positives
legacy_result_matchers["get"] = matchers.Call(
    func=matchers.Attribute(
        attr=matchers.Name(value="get"),
        value=matchers.DoesNotMatch(
            matchers.OneOf(
                matchers.Name(value=matchers.MatchIfTrue(lambda value: value not in {"query", "db", "DBSession"})),
                matchers.Call(
                    func=matchers.Attribute(
                        attr=matchers.OneOf(matchers.Name(value="scalars"), matchers.Name(value="execute"))
                    )
                ),
            )
        ),
    )
)
legacy_result_matcher = matchers.OneOf(*legacy_result_matchers.values())


# legacy_result_matcher_2 = matchers.Call(func=)


class TransformError(Exception):
    """
    Error raised upon encountering a known error while attempting to transform
    the tree.
    """


args_with_db_matcher = matchers.Parameters(
    params=[matchers.ZeroOrMore(), matchers.Param(name=Name(value="db")), matchers.ZeroOrMore()]
)


class SQLAlchemyV2SyntaxTransformer(cst.CSTTransformer):
    def __init__(self) -> None:
        self.db_variables = []
        self.required_imports: set[str] = set()
        # this isn't a 'regular stack' in the tree.
        # we need to take a look at children first to know if we're in a sqlalchemy query context.
        # then going up the tree we can find out when we leave (when it's not an 'attribute/call' node)
        self.sqlalchemy_query_stack = []
        self.count_nodes = []
        self.delete_nodes = []

    def visit_Module(self, node: cst.Module):
        self.module_node = node

    def leave_Module(self, node: cst.Module, updated_node: cst.Module) -> cst.Module:
        """@notes looks like this runs once we're done with a file.
        The transformer collected imports along the way: we add them now.
        """
        if not self.required_imports:
            return updated_node

        import_nodes = []
        # sorting to get deterministic output (makes tests flaky otherwise)
        for required_import in sorted(self.required_imports):
            parsed = libcst.parse_statement(required_import)
            import_nodes.append(parsed.body[0])

        return with_added_imports(updated_node, import_nodes=import_nodes)

    def visit_node_maybe_query_parent(self, node):
        """
        Essentially we have a XX.query(..) `Call` node.
        This Call is part of a tree of `Call` and `Attribute` nodes, something like:

                Expr(
                    value=Call(
                        func=Attribute(
                            value=Call(
                                func=Attribute(
                                    value=Call(
                                        func=Attribute(
                                            value=Name(
                                                value='db',
                                                ...
                                            ),
                                            attr=Name(
                                                value='query',
                                            ),

        """
        maybe_session_call_node = get_nested_node_in_call_or_attribute_chain(node, node_matcher=session_call_matcher)
        if maybe_session_call_node is not None:
            self.sqlalchemy_query_stack.append(maybe_session_call_node)

        maybe_count = get_nested_node_in_call_or_attribute_chain(node, node_matcher=legacy_result_matchers["count"])
        if maybe_count is not None:
            self.count_nodes.append(maybe_count)
        maybe_delete = get_nested_node_in_call_or_attribute_chain(node, node_matcher=delete_call_matcher)
        if maybe_delete is not None:
            self.delete_nodes.append(maybe_delete)

    def leave_node_maybe_query_parent(self, node, updated_node):
        maybe_session_call_node = get_nested_node_in_call_or_attribute_chain(node, node_matcher=session_call_matcher)
        if maybe_session_call_node is not None:
            # print("POPPING")
            # print(node)
            self.sqlalchemy_query_stack.pop()
        maybe_count = get_nested_node_in_call_or_attribute_chain(node, node_matcher=legacy_result_matchers["count"])
        if maybe_count is not None:
            self.count_nodes.pop()

        maybe_delete = get_nested_node_in_call_or_attribute_chain(node, node_matcher=delete_call_matcher)
        if maybe_delete is not None:
            self.delete_nodes.pop()
        # lame 'if None' thing. Doesnt make a lot of sense
        return updated_node if updated_node is not None else node

    def visit_Comparison_left(self, node):
        return self.visit_node_maybe_query_parent(node.left)

    def leave_Comparison_left(self, node):
        return self.leave_node_maybe_query_parent(node.left, None)

    def visit_ComparisonTarget_comparator(self, node):
        return self.visit_node_maybe_query_parent(node.comparator)

    def leave_ComparisonTarget_comparator(self, node):
        return self.leave_node_maybe_query_parent(node.comparator, None)

    def visit_AnnAssign(self, node):
        return self.visit_node_maybe_query_parent(node.value)

    def leave_AnnAssign(self, node, updated_node):
        return self.leave_node_maybe_query_parent(node.value, updated_node)

    def visit_Return(self, node):
        return self.visit_node_maybe_query_parent(node.value)

    def leave_Return(self, node, updated_node):
        return self.leave_node_maybe_query_parent(node.value, updated_node)

    def visit_Assign(self, node):
        return self.visit_node_maybe_query_parent(node.value)

    def leave_Assign(self, node, updated_node):
        return self.leave_node_maybe_query_parent(node.value, updated_node)

    def visit_Expr(self, node: Expr):
        return self.visit_node_maybe_query_parent(node.value)

    def leave_Expr(self, node: "Expr", updated_node: "Expr") -> "Expr":
        return self.leave_node_maybe_query_parent(node.value, updated_node)

    def visit_FunctionDef(self, node: FunctionDef):
        if matchers.matches(node.params, args_with_db_matcher):
            self.db_variables.append(Name("db"))

    def leave_FunctionDef(self, node: "FunctionDef", updated_node: "FunctionDef"):
        if matchers.matches(node.params, args_with_db_matcher):
            self.db_variables.pop()
        return updated_node

    # def visit_Call(self, node: cst.Call) -> bool:
    #     for matcher in session_call_matchers:
    #         if matchers.matches(node, matcher):
    #             return True
    #     # returning False would stop the node 'visiting' (not going into children)
    #     return True

    def leave_Call(self, node: cst.Call, updated_node: cst.Call) -> cst.Call:
        """leave_X is called after children have been visited."""
        if matchers.matches(node, session_call_matcher):
            if self.delete_nodes:
                # turn .query(..) into delete(..)
                self.required_imports.add("from sqlalchemy import delete")
                return updated_node.with_changes(
                    func=Name(value="delete"), args=[arg.with_changes() for arg in node.args]
                )

            self.required_imports.add("from sqlalchemy import select")
            if self.count_nodes:
                # change select(User) into select(func.count(User.id))
                try:
                    sqlalchemy_query_call = self.sqlalchemy_query_stack[-1]
                except IndexError:
                    logger.exception("interpreting 'count' call as false positive, but might be a bug")
                    return updated_node

                self.required_imports.add("from sqlalchemy import func")
                desired = libcst.parse_expression(f"func.count({node.args[0].value.value}.id)")
                return updated_node.with_changes(
                    func=Name(value="select"),
                    args=[Arg(value=desired)],
                )

            return updated_node.with_changes(func=Name(value="select"), args=[arg.with_changes() for arg in node.args])

        rpar = lpar = ()
        if node.rpar:
            rpar = (RightParen(),)
            lpar = (LeftParen(),)
        if matchers.matches(node, delete_call_matcher):
            # wrap in execute and add options if necessary
            # note the db.query(X) is turned into delete(X) but this is not on this node transform.
            # node.args
            session_variable = self.get_session_variable()

            def chain_execution_options(delete_node, some_node):
                if delete_node.args:
                    return Call(
                        func=Attribute(value=some_node.with_changes(), attr=Name("execution_options")),
                        args=[arg.with_changes() for arg in delete_node.args],
                    )
                else:
                    return some_node.with_changes()

            return Call(
                func=Attribute(value=session_variable.with_changes(), attr=Name(value="execute")),
                args=[
                    Arg(
                        value=chain_execution_options(
                            delete_node=node, some_node=updated_node.func.value.with_changes()
                        )
                    )
                ],
                rpar=rpar,
                lpar=lpar,
            )

        if matchers.matches(node, legacy_result_matcher):
            legacy_result_method = node.func.attr.value
            if legacy_result_method == "all":
                session_variable = self.get_session_variable()
                return Call(
                    func=updated_node.func.with_changes(
                        attr=Name(value=legacy_result_method_to_new[updated_node.func.attr.value]),
                        value=Call(
                            Attribute(value=session_variable.with_changes(), attr=Name(value="scalars")),
                            args=[Arg(value=updated_node.func.value.with_changes())],
                        ),
                    ),
                    rpar=rpar,
                    lpar=lpar,
                )
            if legacy_result_method == "get":
                # need to add a `where` clause based on the queried model primary key.
                # assumption: all models have an 'id' field as primary key. Works for us on our `get` use cases.

                # interpreting this as a false positive if too many arguments or if we are not in a sqlalchemy context.
                if len(node.args) > 1:
                    return updated_node
                try:
                    sqlalchemy_query_call = self.sqlalchemy_query_stack[-1]
                except IndexError:
                    query_preload_node = get_nested_node_in_call_or_attribute_chain(
                        node, node_matcher=matchers.Call(func=matchers.Attribute(attr=matchers.Name("query_preload")))
                    )
                    if query_preload_node is not None:
                        # wrap in execute and add a where clause to filter like regular get.
                        model_name_node = query_preload_node.func.value
                        desired = libcst.parse_expression(
                            f"{model_name_node.value}.id == {self.module_node.code_for_node(node.args[0].value)}"
                        )
                        session_variable = self.get_session_variable()
                        return Call(
                            func=updated_node.func.with_changes(
                                attr=Name(value=legacy_result_method_to_new[updated_node.func.attr.value]),
                                value=Call(
                                    Attribute(value=session_variable.with_changes(), attr=Name(value="execute")),
                                    args=[
                                        Arg(
                                            value=Call(
                                                Attribute(
                                                    value=updated_node.func.value.with_changes(),
                                                    attr=Name(value="where"),
                                                ),
                                                args=[Arg(value=desired)],
                                            )
                                        )
                                    ],
                                ),
                            ),
                            rpar=rpar,
                            lpar=lpar,
                        )

                    logger.exception("interpreting 'get' call as false positive, but might be a bug")
                    return updated_node

                session_variable = self.get_session_variable()

                # this makes the extra assumption that a variable is passed to `get` (making the arg node a `Name`).
                desired = libcst.parse_expression(
                    f"{sqlalchemy_query_call.args[0].value.value}.id == "
                    f"{self.module_node.code_for_node(node.args[0].value)}"
                )
                return Call(
                    func=updated_node.func.with_changes(
                        attr=Name(value=legacy_result_method_to_new[updated_node.func.attr.value]),
                        value=Call(
                            Attribute(value=session_variable.with_changes(), attr=Name(value="execute")),
                            args=[
                                Arg(
                                    value=Call(
                                        Attribute(
                                            value=updated_node.func.value.with_changes(), attr=Name(value="where")
                                        ),
                                        args=[Arg(value=desired)],
                                    )
                                )
                            ],
                        ),
                    ),
                    rpar=rpar,
                    lpar=lpar,
                )

            if legacy_result_method == "first":
                # if there's an 'order by' clause, we want to add `limit(1)`.
                # we could just always add limit(1)... didn't do it here but maybe it was the wiser choice.
                order_by = get_nested_node_in_call_or_attribute_chain(
                    node, node_matcher=matchers.Attribute(value=matchers.Call(), attr=matchers.Name(value="order_by"))
                )
                if order_by is not None:
                    session_variable = self.get_session_variable()
                    return Call(
                        func=updated_node.func.with_changes(
                            attr=Name(value=legacy_result_method_to_new[updated_node.func.attr.value]),
                            value=Call(
                                Attribute(value=session_variable.with_changes(), attr=Name(value="scalars")),
                                args=[
                                    Arg(
                                        value=Call(
                                            Attribute(
                                                value=updated_node.func.value.with_changes(), attr=Name(value="limit")
                                            ),
                                            args=[Arg(value=Integer(value="1"))],
                                        )
                                    )
                                ],
                            ),
                        ),
                        rpar=rpar,
                        lpar=lpar,
                    )

            if legacy_result_method == "count":
                session_variable = self.get_session_variable()
                return Call(
                    func=updated_node.func.with_changes(
                        attr=Name(value=legacy_result_method_to_new[updated_node.func.attr.value]),
                        value=Call(
                            Attribute(value=session_variable.with_changes(), attr=Name(value="execute")),
                            args=[Arg(value=updated_node.func.value.with_changes())],
                        ),
                    ),
                    rpar=rpar,
                    lpar=lpar,
                )

            session_variable = self.get_session_variable()
            return Call(
                func=updated_node.func.with_changes(
                    attr=Name(value=legacy_result_method_to_new[updated_node.func.attr.value]),
                    value=Call(
                        Attribute(
                            value=session_variable.with_changes(),
                            attr=Name(value="scalars" if legacy_result_method == "first" else "execute"),
                        ),
                        args=[Arg(value=updated_node.func.value.with_changes())],
                    ),
                ),
                rpar=rpar,
                lpar=lpar,
            )

        return updated_node

    def leave_Attribute(self, node: cst.Attribute, updated_node: cst.Attribute) -> cst.Attribute:
        # change all calls to `.filter` if they happen in a sqlalchemy context
        if matchers.matches(node, filter_generic_call_matcher) and len(self.sqlalchemy_query_stack):
            return updated_node.with_changes(attr=Name(value="where"))
        return updated_node

    def get_session_variable(self):
        """note this function has a side effect (might add an import)"""
        try:
            session_variable = self.sqlalchemy_query_stack[-1].func.value
        except IndexError:
            # we are calling a result method but without an explicit session.
            # it could be entirely unrelated code. Or just sqlalchemy code not starting with `db.`, like a simple
            # `query.all()` (with query being a variable).
            try:
                session_variable = self.db_variables[-1]
            except IndexError:
                self.required_imports.add("from app.session import DBSession")
                session_variable = Name("DBSession")
        return session_variable


def get_nested_node_in_call_or_attribute_chain(node, node_matcher):
    inner_node = node
    while True:
        if matchers.matches(inner_node, node_matcher):
            return inner_node
        elif matchers.matches(inner_node, matchers.Call()):
            inner_node = inner_node.func
        elif matchers.matches(inner_node, matchers.Attribute()):
            inner_node = inner_node.value
        else:
            break
