# MMx_Tool

[![Powered by Kedro](https://img.shields.io/badge/powered_by-kedro-ffc900?logo=kedro)](https://kedro.org)

## Overview

This is your new Kedro project, which was generated using `kedro 1.0.0`.

Take a look at the [Kedro documentation](https://docs.kedro.org) to get started.

## Rules and guidelines

In order to get the best out of the template:

* Don't remove any lines from the `.gitignore` file we provide
* Make sure your results can be reproduced by following a data engineering convention
* Don't commit data to your repository
* Don't commit any credentials or your local configuration to your repository. Keep all your credentials and local configuration in `conf/local/`

## How to install dependencies

Declare any dependencies in `requirements.txt` for `pip` installation.

To install them, run:

```
pip install -r requirements.txt
```

## How to run your Kedro pipeline

You can run your Kedro project with:

```
kedro run
```

## How to check: **if budget is unchanged, does optimization give a better split?**

Good call: this is a **counterfactual test** and should be run with a fixed total budget.
It is not automatically true in every run unless you enforce it in config.

1. Enforce no total-budget change in `conf/base/optimization/parameters.yml`:

   - `optimization.optimization_config.budget.enforce_total: true`
   - Set `optimization.optimization_config.budget.total_budget_spend` to your baseline spend.
   - Keep a small `optimization.optimization_config.budget.tolerance` (for solver precision).

   Optional: if you want **no channel-level constraints**, remove `channel_bounds.overall`
   entries and set `channel_bounds.default.min_multiplier` / `max_multiplier` to `null`.
   With fixed total budget, this gives only non-negativity + total-budget constraints.

2. Run optimization:

   ```
   kedro run
   ```

3. Validate budget parity from `Data/08_reporting/budget_comparison.csv`:

   - Sum **only** rows where `report_level == "overall"` (to avoid double counting segment rows).
   - Compare `sum(current_budget)` vs `sum(optimized_budget)` on those rows.
   - If the absolute difference is within tolerance, budget is unchanged; only channel split changed.
   - **Important:** parity is checked on the **total** (sum across channels), not channel-by-channel.
     Channel-level values are expected to change in optimization.

   Example check:

   ```bash
   python - <<'PY'
   import pandas as pd
   df = pd.read_csv('Data/08_reporting/budget_comparison.csv')
   x = df[df['report_level'] == 'overall']
   cur = x['current_budget'].sum()
   opt = x['optimized_budget'].sum()
   print({'current_total': cur, 'optimized_total': opt, 'delta': opt-cur})

   PY
   ```

   Tiny deltas (for example `1e-11`) are floating-point noise and should be treated as parity pass.

4. Validate whether split is better using `Data/08_reporting/impact_summary.csv`:

   - Compare total `Historical Sales` vs total `Scenario Sales`.
   - Compare total historical ROI (`Historical Sales / Historical Spends`) vs
     scenario ROI (`Scenario Sales / Scenario Spend`).
   - If sales and/or ROI improve while budget is equal, optimizer found a better split.

5. Practical decision rule:

   - **Better split**: same total budget (within tolerance) + higher scenario sales/ROI.
   - **Not better**: same budget but no scenario lift, or budget parity is violated.

This answers exactly: *"If I do not change budget, does optimizer allocate it better?"*

Output separation now available:
- `Data/08_reporting/modeling_impact_summary.csv` and `Data/08_reporting/modeling_impact_hcp_week.csv` for **model-only impact** (pre-optimization baseline view, produced in the modeling pipeline).
  - Modeling file includes: `ROI`, `MROI`, `Modeling Impact` (`sum(feature_df[channel]) * coefficient`),
    `Abs % in Total Impact`, `Baseline Impact`, and `Carryover Impact` (`Total Impact - Baseline Impact`).
- `Data/08_reporting/impact_summary.csv` and `Data/08_reporting/impact_hcp_week.csv` for **post-optimization scenario impact**.

## How to test your Kedro project

Have a look at the file `tests/test_run.py` for instructions on how to write your tests. You can run your tests as follows:

```
pytest
```

You can configure the coverage threshold in your project's `pyproject.toml` file under the `[tool.coverage.report]` section.


## Project dependencies

To see and update the dependency requirements for your project use `requirements.txt`. You can install the project requirements with `pip install -r requirements.txt`.

[Further information about project dependencies](https://docs.kedro.org/en/stable/kedro_project_setup/dependencies.html#project-specific-dependencies)

## How to work with Kedro and notebooks

> Note: Using `kedro jupyter` or `kedro ipython` to run your notebook provides these variables in scope: `context`, 'session', `catalog`, and `pipelines`.
>
> Jupyter, JupyterLab, and IPython are already included in the project requirements by default, so once you have run `pip install -r requirements.txt` you will not need to take any extra steps before you use them.

### Jupyter
To use Jupyter notebooks in your Kedro project, you need to install Jupyter:

```
pip install jupyter
```

After installing Jupyter, you can start a local notebook server:

```
kedro jupyter notebook
```

### JupyterLab
To use JupyterLab, you need to install it:

```
pip install jupyterlab
```

You can also start JupyterLab:

```
kedro jupyter lab
```

### IPython
And if you want to run an IPython session:

```
kedro ipython
```

### How to ignore notebook output cells in `git`
To automatically strip out all output cell contents before committing to `git`, you can use tools like [`nbstripout`](https://github.com/kynan/nbstripout). For example, you can add a hook in `.git/config` with `nbstripout --install`. This will run `nbstripout` before anything is committed to `git`.

> *Note:* Your output cells will be retained locally.

## Package your Kedro project

[Further information about building project documentation and packaging your project](https://docs.kedro.org/en/stable/tutorial/package_a_project.html)
