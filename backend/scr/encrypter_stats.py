class StatsManager:
    def __init__(self):
        self.total = 0
        self.scanned = 0
        self.fixed = 0
        self.skipped = 0

    def reset(self, total_files: int = 0):
        self.total = total_files
        self.scanned = 0
        self.fixed = 0
        self.skipped = 0

    def update_stats(self, **kwargs):
        # Accepts scanned, fixed, skipped updates
        for k, v in kwargs.items():
            if hasattr(self, k):
                try:
                    setattr(self, k, int(v))
                except Exception:
                    setattr(self, k, v)

    def summary(self):
        return {
            'total': self.total,
            'scanned': self.scanned,
            'fixed': self.fixed,
            'skipped': self.skipped
        }
