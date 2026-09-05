from .components.component import Component


class CurrentDict(dict):
    """
    A dictionary that stores components and
    their corresponding currents.

    It allows access to its items using both the
    component id and the component instance.
    """

    def __getitem__(self, key: str | Component):
        if isinstance(key, Component):
            return super().__getitem__(key)
        else:
            ## Find a component with the given id
            for comp in self.keys():
                if comp.id == key:
                    return super().__getitem__(comp)
            raise KeyError(f"Component with id {key} not found")

    def __setitem__(self, key: Component, value):
        assert isinstance(key, Component), "Key must be a Component instance"
        super().__setitem__(key, value)


