# Engineering decisions

- Use the Python standard library for the static release. The Windows sample
  runs without a browser download or package installation.
- Keep local HTML input explicit and outside the network URL code path.
- Keep query processing deterministic with token cosine ranking. Future
  semantic ranking can use the same scored-passage boundary.
- Keep real HTTP transport behind the access policy. Tests exercise it at
  deterministic boundaries without hitting arbitrary sites.
- Use MIT for this source release. Runtime code uses the Python standard
  library. Fixture documents were authored for this project.
