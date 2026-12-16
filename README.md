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
