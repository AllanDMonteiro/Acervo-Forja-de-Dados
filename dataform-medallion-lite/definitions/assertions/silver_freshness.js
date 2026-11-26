// Falha se alguma silver não recebeu dado de ontem: conector parado vira erro visível no workflow.
const { brands } = require("includes/brands");

brands.forEach((b) =>
  Object.keys(b.platforms).forEach((p) =>
    assert(`freshness_${b.id}_${p}`, { tags: ["freshness"] }).query((ctx) => `
      SELECT MAX(date) AS last_date
      FROM ${ctx.ref(`${b.id}_${p}_silver`)}
      HAVING MAX(date) IS NULL OR MAX(date) < DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY)
    `)
  )
);
