import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = BASE_DIR / "Dataset" / "campaign_data.csv"
WEEKLY_DATASET_DIR = BASE_DIR / "Dataset" / "weekly"


class Settings:
  def __init__(self) -> None:
    dataset_env = os.getenv("DATASET_PATH")
    self.dataset_path = Path(dataset_env) if dataset_env else DEFAULT_DATASET
    
    # Weekly dataset directory should be in the same parent as the dataset file
    if dataset_env:
      self.weekly_dataset_dir = self.dataset_path.parent / "weekly"
    else:
      self.weekly_dataset_dir = WEEKLY_DATASET_DIR
    
    self.use_weekly_files = os.getenv("USE_WEEKLY_FILES", "true").lower() == "true"
    self.timezone = os.getenv("APP_TIMEZONE", "Asia/Seoul")
    self.week_window = int(os.getenv("WEEK_WINDOW", "0"))  # 0 means load all available weeks
    self.app_env = os.getenv("APP_ENV", "development")
    self.refresh_minutes = int(os.getenv("DATA_REFRESH_MINUTES", "15"))
    self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
    # Optional external news key used for trend enrichment.
    self.newsapi_key = os.getenv("NEWSAPI_KEY", "")

  def validate(self) -> None:
    # Check if weekly files exist and are being used
    if self.use_weekly_files and self.weekly_dataset_dir.exists():
      weekly_files = list(self.weekly_dataset_dir.glob("*.csv"))
      # Exclude summary file
      weekly_files = [f for f in weekly_files if not f.name.startswith("_")]
      if len(weekly_files) > 0:
        print(f"✅ Using weekly dataset files: {len(weekly_files)} weeks available")
        return
      else:
        print(f"⚠️  No weekly files found in {self.weekly_dataset_dir}, falling back to full dataset")
    
    # Fall back to full dataset
    if not self.dataset_path.exists():
      raise FileNotFoundError(
        f"Dataset not found at {self.dataset_path}. "
        "Set DATASET_PATH env var or place the CSV inside Dataset/."
      )


settings = Settings()
