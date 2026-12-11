# Running and deploying BioInsight AI

Three ways to run the app, from easiest to most public.

## 1. One-click on your Windows laptop

First time only: double-click **`setup_windows.bat`** in the `bioinsight-ai` folder. It:

1. checks that Python 3.12 is installed (through the `py` launcher, so the old MGLTools Python is never used),
2. creates `.venv` if it does not exist,
3. installs the pinned packages and the project,
4. runs the environment check.

Every time after that: double-click **`run_app.bat`**. Your browser opens at http://localhost:8501.
Close the black window to stop the app.

If no data has been prepared yet, press **Set up data now** on the Home page. The app runs the
remaining steps (download, preprocess, statistics, models, interpretation) and shows each step's
output. Steps that are already done are skipped.

## 2. VS Code

Run and Debug (Ctrl+Shift+D) > **Run BioInsight AI (Streamlit)** > F5. See [phase_reports/VSCODE.md](phase_reports/VSCODE.md).

## 3. Free public website on Streamlit Community Cloud

This gives you a link such as `https://<your-app-name>.streamlit.app` to put on your CV and LinkedIn.

**Before you start:** your code must be on GitHub (it is: `Kalai-coder-DS/BioInsight-AI`). Data,
models and results are *not* in GitHub (they are in `.gitignore`), so the online app starts empty
and prepares its own data.

**Steps**

1. Go to https://share.streamlit.io and sign in with your GitHub account. Allow Streamlit to see your repositories.
2. Click **Create app** (top right), then choose to deploy from a GitHub repository.
3. Fill in:
   - Repository: `Kalai-coder-DS/BioInsight-AI`
   - Branch: `main`
   - Main file path: `app.py`
   - App URL: choose a short name, for example `bioinsight-ai`
4. Open **Advanced settings** and set **Python version** to **3.12** (the same as your laptop).
   Leave Secrets empty. The optional AI rewording stays off.
5. Click **Deploy**. The first build installs the packages from `requirements.txt` and takes a few minutes.
6. When the app opens, press **Set up data now** on the Home page. It downloads both studies from
   NCBI GEO and runs every step. This takes a few minutes; you only do it once per server start.

**Good to know**

| Topic | What happens |
| --- | --- |
| Which packages are installed | `requirements.txt` (Streamlit Cloud uses it before `pyproject.toml`). The project itself is not installed; `app.py` adds the `src` folder to Python's path so it still works. |
| Memory | Community Cloud gives roughly 690 MB to 2.7 GB. Measured peak on full-size data here: about 520 MB for training plus all summaries. Caches are capped and memory is released between steps. |
| Sleeping | An app with no visitors for 12 hours goes to sleep. Anyone can wake it with the button on the sleep page. |
| Data after a restart | The server's disk is temporary. After a reboot or sleep, press **Set up data now** again. |
| Two visitors at once | A lock file stops two setups running together; the second visitor sees "already being prepared". |
| Updating | Every push to `main` on GitHub redeploys the app automatically. |
| "More than one requirement file" warning | Harmless. Streamlit Cloud sees both `requirements.txt` and `pyproject.toml` and uses `requirements.txt`. |
| "Oh no. Error running app" right after "Welcome to Streamlit!" in the log | Streamlit was waiting for its first-run e-mail question, so the health check failed. Fixed in `.streamlit/config.toml` with `headless = true`. If you see it, check that file was pushed, then choose **Reboot app**. |
| Something went wrong | In the app's menu choose **Manage app** to see the logs; copy the red error text into the project thread. If it says the app went over its resource limits, choose **Reboot** and press Set up data now again. |

Limits quoted from the Streamlit documentation (they may change without notice):
https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app and
https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies

**Responsible use:** the public app shows the same "research and education only, not a diagnostic
tool" notices as your laptop version. Do not upload any patient data to it.
