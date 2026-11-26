// Declara as tabelas brutas (carregadas pelos conectores) para o grafo de dependências.
const { brands } = require("includes/brands");

brands.forEach((b) =>
  Object.entries(b.platforms).forEach(([platform, table]) =>
    declare({ database: dataform.projectConfig.vars.raw_project, schema: b.raw_dataset, name: table })
  )
);
