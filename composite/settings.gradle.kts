rootProject.name = "composite-root"

// The root build only includes another build. The Java project lives in "inc".
includeBuild("inc")
