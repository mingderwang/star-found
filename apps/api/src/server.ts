import { buildApp } from "./index";

const port = Number(process.env.PORT ?? 3000);
const app = buildApp();

app.listen(port, () => {
  console.log(`star-found-api listening on :${port}`);
});

export default app;
