"""What every error of the factory has in common."""


class FactoryError(Exception):
    """Something is wrong that the user should read. Lists every problem found."""

    def __init__(self, problems: str | list[str]):
        self.problems = [problems] if isinstance(problems, str) else problems
        super().__init__("; ".join(self.problems))
