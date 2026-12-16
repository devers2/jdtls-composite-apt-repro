# jdtls: annotation processing is not configured for projects of an included build

Minimal reproduction for an eclipse.jdt.ls issue.

- `single/`: a plain Gradle build with a QueryDSL annotation processor.
- `composite/`: the same project, moved into `inc/` and pulled in from the root with `includeBuild("inc")`.

`Book` is a JPA entity, and `BookQueries` uses `QBook`, which the QueryDSL processor generates.
`gradle compileJava` succeeds in both `single/` and `composite/inc/`.

## Result

| Project | `.factorypath` written | Diagnostics in `BookQueries.java` |
|---|---|---|
| `single/` | yes | none |
| `composite/` | no | `QBook cannot be resolved to a type`, `QBook cannot be resolved to a variable` |

Checked with jdtls 1.63.0 and 1.64.0 (202612071418), Gradle 9.9.4, JDK 25 running jdtls, Java 17 toolchain.

## Steps

`scripts/check.py` starts jdtls without an editor, imports the folder, waits for `ServiceReady`,
and prints the error diagnostics and any `.factorypath` it finds.

```sh
python3 scripts/check.py <jdtls install dir> single     # errors=0, factorypath: .factorypath
python3 scripts/check.py <jdtls install dir> composite  # errors=2, no .factorypath
```

The same errors appear in Neovim (nvim-jdtls), which uses jdtls' own Gradle import.
VS Code uses the Gradle Build Server by default, which builds with Gradle, so it is not affected in its default setup.
