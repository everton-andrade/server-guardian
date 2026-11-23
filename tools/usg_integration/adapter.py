"""Plans only: deliberately does not expose audit/fix execution."""

import shutil


class Adapter:
    def prepare(self):
        return dict(
            schema_version=1,
            status="preparation_only",
            usg=shutil.which("usg"),
            pro=shutil.which("pro"),
            benchmark_verified=False,
            next_steps=[
                "Privately attach Ubuntu Pro",
                "Verify installed benchmark/profile",
                "Capture authorized real audit XML",
            ],
            execution_enabled=False,
        )

    def command(self, operation, profile="cis_level1_server", timeout=1800):
        if operation != "audit" or profile != "cis_level1_server":
            raise ValueError("Only reference audit can be planned; fix is blocked")
        if type(timeout) is not int or not 1 <= timeout <= 3600:
            raise ValueError("Invalid deadline")
        return dict(
            argv=["usg", "audit", profile],
            timeout=timeout,
            lock_required=True,
            privileged_runner="not_integrated",
            executable=False,
        )
