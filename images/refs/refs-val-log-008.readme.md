# refs-val-log-008

**Facts** (generated from the build log and the tally): an image.

The log record that ends the last transaction, and all behind it, made zero, as if the machine had stopped before it was written. It starts from refs-val-log-parts; a reader with the mistake: a reader applies every sound record and does not ask for the commit flag, and its user sees a change half done.
