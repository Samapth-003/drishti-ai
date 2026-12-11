# Known limitations

- The first release handles static HTML. It does not render JavaScript,
  interact with browser controls, open document attachments or follow
  page links.
- Redirects stay on the original host. Response MIME types, encodings and
  robots handling cover a documented subset. Some sites will be unavailable.
- Complex HTML, merged table cells, multilingual token segmentation and
  JavaScript-supplied metadata need further support.
- SHA-256 identifies response bytes. Near-duplicate detection, stored change
  history, confidence calibration and adaptive strategy reuse are pending.
- Live website behavior and Windows ARM64 execution remain unverified.
