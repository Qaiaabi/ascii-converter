# Publishing the repository on GitHub

This checkout is prepared for a public GitHub repository, but it has not been uploaded. Before publishing:

1. Create an empty public repository named `ascii-converter` under the account or organization that should own the project. Do not initialize it with a README, license, or `.gitignore`, because those files are already present here.
2. Review the files one last time. Keep personal videos, generated output, `.venv`, logs, credentials, and local settings out of Git. The `.gitignore` covers the usual local artifacts.
3. From the project root, run:

   ```bash
   git init
   git add .
   git status --short
   git diff --cached --stat
   git commit -m "Prepare ASCII Converter alpha.3 for public development"
   git branch -M main
   git remote add origin https://github.com/YOUR_GITHUB_USERNAME/ascii-converter.git
   git push -u origin main
   ```

   Replace `YOUR_GITHUB_USERNAME` with the actual GitHub account or organization name.
4. Enable Issues and Discussions if desired. GitHub Actions should run the test workflow on pushes and pull requests.
5. Do not create a stable `v1.0.0` release yet. This is an alpha pre-release, and Windows live wallpaper plus real Windows GUI validation are still outstanding.

When ready to publish this alpha as a GitHub pre-release:

```bash
git tag -a v1.0.0-alpha.3 -m "ASCII Converter v1.0.0-alpha.3"
git push origin v1.0.0-alpha.3
```

Then create a GitHub Release from that tag and mark it as a pre-release. Attach platform-specific build artifacts only after they have been built and tested on their target operating systems.
