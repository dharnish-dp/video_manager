"""Stand-in poster for --dry-run and tests: prints what it would post and uploads nothing."""


class Fake:
    def __init__(self, name):
        self.name = name

    def post(self, cfg, file_path, details):
        print(f"    [dry run] would post to {self.name}: {details[self.name]}")
        return f"dry-run-{self.name}"
