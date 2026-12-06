# Working on the project

Setup and running are in the README. This file is about how we work together with git.

1. Get the latest version and make your own branch:
   ```bash
   git checkout main
   git pull
   git checkout -b my-branch
   ```

2. Commit your changes as you go:
   ```bash
   git add <files you changed>
   git commit -m "Short description"
   ```

3. Push the branch and open a pull request on GitHub:
   ```bash
   git push -u origin my-branch
   ```

4. Before starting new work, get everyone else's changes:
   ```bash
   git checkout main
   git pull
   git checkout my-branch
   git merge main
   ```

Rules:

- Don't commit the data files (`.gitignore` already stops this).
- Don't rename the CSV columns, all the analysis code uses them.
- Run `python -m pytest tests/ -v` before pushing.
