# Run in the fixture directory. Training is deliberately deterministic.
dir.create("models", showWarnings = FALSE)
for (year in c(2025, 2027)) {
  mult <- if (year == 2025) 1 else 2
  sev_scale <- if (year == 2025) 2000 else 2500
  data <- data.frame(n = mult*c(0,1,1,2,2), units = 1, score_window_py = 1,
                     cost = sev_scale*c(.8,.9,1,1.1,1.2))
  f <- glm(n ~ offset(log(units * score_window_py)), data=data, family=poisson())
  s <- glm(cost ~ 1, data=data, family=Gamma(link="log"))
  saveRDS(f, sprintf("models/stl-freq-%s.rds",year),version=2)
  saveRDS(s, sprintf("models/stl-sev-%s.rds",year),version=2)
}
