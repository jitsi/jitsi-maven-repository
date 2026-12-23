# Jitsi Maven Repository

This repository is a Maven repository for Jitsi artifacts. Maven and Gradle read
it through the raw URL:

```
https://github.com/jitsi/jitsi-maven-repository/raw/master/releases
```

## Use it

Maven:

```xml
<repositories>
  <repository>
    <id>jitsi-maven-repository-releases</id>
    <url>https://github.com/jitsi/jitsi-maven-repository/raw/master/releases</url>
    <snapshots><enabled>false</enabled></snapshots>
  </repository>
</repositories>
```

Gradle:

```gradle
repositories {
    maven { url "https://github.com/jitsi/jitsi-maven-repository/raw/master/releases" }
}
```

## Old versions

This repository does not keep all old versions. The full history up to the
restructure is in
[jitsi/jitsi-maven-repository-archive](https://github.com/jitsi/jitsi-maven-repository-archive).
If you need a version that is not here, add the archive as a second repository:

```
https://github.com/jitsi/jitsi-maven-repository-archive/raw/master/releases
```

The restructure kept these versions:

- All versions of the Jitsi Meet Android SDK (`org.jitsi.react:jitsi-meet-sdk`) and their dependencies.
- All releases of the Jitsi fork of Smack (`org.igniterealtime.smack`).
- The versions that the default branches and the recent release tags of the Jitsi
  Java projects use, and their dependencies.
- One old snapshot in `snapshots/`, because jigasi uses it:
  `org.jitsi:jitsi-webrtcvadwrapper:1.0-20200414.144800-2`.

## Rules for publishing

- Publish releases only. Do not publish `-SNAPSHOT` versions.
- Do not change a version after you publish it. Publish a new version.
- Do not publish bundles (`-archive.zip`, `-dependencies.jar`).
- Keep each file below 50 MB.
- After you add or remove a version, run `tools/rebuild-metadata.py . <artifact directory>`.
  The script writes `maven-metadata.xml` and its checksums from the version directories.

## Publishing from GitHub Actions

A library publishes with the action `.github/actions/publish`. Its release job does these steps:

1. Build and sign the release into a staging folder:
   `mvn -Drelease=true -DskipTests -DaltDeploymentRepository=staging::default::file://<folder> deploy`.
2. Check out `/tools/` and `/.github/actions/` of this repository at a pinned commit.
3. Call the action by its local path, with the staging folder, the client ID and the private key
   of the GitHub App that can push to this repository, and `central: 'true'` or `'false'`.

Do not call the action as `jitsi/jitsi-maven-repository/.github/actions/publish@<sha>`. Then the
runner downloads an archive of the whole repository, which is more than 2 GB.

```yaml
- uses: actions/checkout@<sha> # <tag>
  with:
    repository: jitsi/jitsi-maven-repository
    ref: <commit of jitsi-maven-repository>
    path: jitsi-maven-repository
    filter: blob:none
    sparse-checkout: |
      /tools/
      /.github/actions/
    sparse-checkout-cone-mode: false
    persist-credentials: false
- uses: ./jitsi-maven-repository/.github/actions/publish
  with:
    staging-dir: ${{ runner.temp }}/staging
    central: 'true'
    client-id: ${{ vars.JMR_PUBLISH_CLIENT_ID }}
    private-key: ${{ secrets.JMR_PUBLISH_PRIVATE_KEY }}
```

The action runs `tools/publish.py` from the same checkout, so the pinned commit covers the tools too.

The action adds the version folders to `releases/` and pushes them to `master`. If `central` is
`'true'`, it starts the workflow `central-sync.yml`.

The workflow `central-sync.yml` uploads version folders of this repository to Maven Central, with
the same files. It skips a folder that Maven Central has already. To start it by hand, open
**Actions > Sync to Maven Central > Run workflow**, and give the version folders, separated by
spaces. Example: `org/jitsi/jicoco-config/1.1-190-ge52cce5`. Only folders under `org/jitsi/` are
accepted. Each `.pom`, `.jar` and `.aar` file must have an `.asc` signature. The versions that were
in this repository before the publish action have no signatures, so they cannot go to Maven Central.

If the sync fails, the workflow opens an issue in this repository.

The optional inputs `source-name` and `source` of the action set the name and the
`<owner>/<repo>@<sha>` in the commit message. Use them when the workflow that calls the action is
not in the repository of the source code.

## The Smack fork

GitHub Actions is off in jitsi/Smack. The workflow `release-smack.yml` of this repository makes the
releases of the fork (`org.igniterealtime.smack`, versions `4.4.8-jitsi-N`). To make a release:

1. In jitsi/Smack, change the file `version` on the branch `4.4.8-jitsi`, for example to
   `4.4.8-jitsi-8`.
2. Open **Actions > Release the Smack fork > Run workflow**, and start it on `master`.

The workflow builds the head of `4.4.8-jitsi`, runs the tests, signs the files, and publishes them
with the action. It does nothing if the version is in this repository already. The fork does not
go to Maven Central. The publish job publishes only files under
`org/igniterealtime/smack/<artifact>/<version>/`.

The workflow needs access to the organization secrets `GPG_KEY`, `GPG_PW` and
`JMR_PUBLISH_PRIVATE_KEY`, and to the organization variable `JMR_PUBLISH_CLIENT_ID`.

Tests of the tools: `python3 -m unittest discover -s tools -p 'test_*.py'`.
