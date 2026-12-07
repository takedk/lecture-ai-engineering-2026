# 第7回 解答

## 演習

<!-- アカウント ID・メールアドレス・トークン・パスワード・画面の URL は書かないでください。`aws sts get-caller-identity` の `Arn` にはメールアドレスが含まれるので貼りません。plan は、problem.md の STEP 3 の手順 5 のコマンド（`terraform show -no-color day7.tfplan | sed ...`）の結果から貼ります。終わらなかった STEP は、空欄のままでかまいません。 -->

- STEP 3 の plan の最後の行：
- STEP 3 の plan のうち、`aws_lambda_function.chat` のブロック（`# aws_lambda_function.chat will be created` の行から、対応する `}` まで）：

```text

```

- STEP 4 の apply の最後の行：
- STEP 4 の `cloudfront_distribution_id`：
- STEP 5 のログイン前の API の結果（`curl` の 1 行目）：
- STEP 5 の Lambda のログ（STEP 5 の手順 7 のコマンドで表示された行）：

```text

```

- 気づき・疑問：AWS のアカウントとログイン情報が手元に無く、作業環境にも AWS CLI の認証が無いため、STEP 1〜5（SSO ログイン、state 用バケット作成、plan、apply、公開 URL での確認）は実行していない。上の各欄は空欄のままにしている。代わりに、AWS に接続せずにできる確認を宿題の欄に書いた。

## 宿題

<!-- 基礎・実装・発展1・発展2の順に進め、できたところまで書いて提出します。 -->

- どこまで進んだか：基礎のうち、AWS に接続せずにできる部分まで（実際の初回デプロイ、公開 URL とログでの動作確認は未実施）。実装は、手元でコードを 1 か所変えて確かめたところまで（再デプロイは未実施）。発展1・発展2 は未着手。
- やったこと：
  - 第7回の更新（`5600938`）を `lec07` ブランチに取り込み、`simplechat/` の Terraform・Lambda・画面を読んだ。
  - `terraform init -backend=false` のあと、`terraform fmt -check` と `terraform validate` を実行し、設定が正しいことを確認した（Terraform 1.10.5。state の保存先と AWS には接続していない）。
  - `simplechat/frontend` で `npm ci` と `npm run build` を実行し、`build/` に `index.html` と `assets/index-<ハッシュ>.js`・`.css` ができることを確認した。
  - Bedrock と boto3 を偽物に差し替えた `tests/test_simplechat_lambda.py` を追加し、Lambda が組み立てる Nova のリクエストと、成功・400・500 の応答、CORS ヘッダーを確かめた。`uv run pytest -q` で 36 件成功。
  - AWS のリソースは 1 つも作っていない。料金はかかっていない。
- 基礎の記録（動作・公開範囲・構成・月額試算。実装・発展1・発展2 は下の欄に書きます）：
  - 動作：実際の Lambda のログ（時刻、モデル、トークン数、実行時間）は取れていない。手元の偽物の Bedrock では、`MODEL_ID` の既定値 `us.amazon.nova-lite-v1:0` が `invoke_model` に渡り、リクエストの `inferenceConfig` が `maxTokens=512`、`temperature=0.7`、`topP=0.9` になることを確認した。会話履歴は新しい側から最大件数だけ使われ、先頭が assistant のときは捨てられる。想定外のエラーでは、画面に `Internal server error` だけが返り、詳しい内容はログにだけ出る。
  - 公開範囲（Terraform を読んで確かめたもの。実際の URL では未確認）：画面は CloudFront 経由で配信され、S3 バケットのパブリックアクセスはすべてブロックされ、CloudFront からだけ読める（Origin Access Control）。画面の URL は誰でも開けるが、チャットの API（`POST /chat`）は Cognito の認証が必要で、ログインしないと 401 になる設計。`OPTIONS` だけは認証なし（CORS 用）。Cognito は管理者作成のみで、サインアップはできず、`allowed_emails` に書いたアドレスだけがログインできる。
  - 構成：`terraform/*.tf` の `resource` は全部で 30 個（`api_gateway.tf` 13、`frontend_hosting.tf` 6、`lambda.tf` 5、`cognito.tf` 3、`frontend_upload.tf` 3）。講義の表との対応は、CDN が `aws_cloudfront_distribution.website`、画面の保存が `aws_s3_bucket.website` と `aws_s3_object.*`、認証が `aws_cognito_user_pool.chatbot` と `aws_cognito_user_pool_client.chatbot`、API の入口が `aws_api_gateway_rest_api.chatbot` と `aws_api_gateway_stage.prod`、処理が `aws_lambda_function.chat`、権限が `aws_iam_role_policy.chat_lambda_bedrock`、ログが `aws_cloudwatch_log_group.chat_lambda`。`terraform state list` は apply していないので実行できていない。
  - 月額試算（実測ではなく仮定による計算）：利用者 100 人 × 1 日 10 回 × 20 日 = 20,000 回と仮定。1 回あたりは、入力 200 トークン、出力 300 トークンと仮定した（Lambda の応答上限が 512 トークン。実際の `usage` はログが無いので確かめていない。会話を続けると入力はもっと増える）。Amazon Nova Lite の us-east-1 のオンデマンド単価は、入力 $0.06 / 100 万トークン、出力 $0.24 / 100 万トークン（AWS Price List の公開データ、2026-12-04 版で確認）。入力は 20,000 × 200 = 400 万トークンで $0.24、出力は 20,000 × 300 = 600 万トークンで $1.44、推論の月額は約 $1.68。Lambda・API Gateway・CloudFront・S3・CloudWatch Logs の料金は計算していない（無料利用枠の条件も未確認）。
- AI ツールを使った箇所と、自分で確かめた範囲：テストコードと、この記録の下書きは AI ツールで作った。`terraform validate`、`npm run build`、`uv run pytest -q` は実際に実行して結果を見た。AWS 上の動作に関する記述は、すべて Terraform と Lambda のコードを読んだ内容で、実環境では確かめていない。
- 気づき・疑問：Terraform の `validate` は AWS に接続せずに通るが、`plan` は `aws_caller_identity` などの実行先を読むため、認証が無いと確かめられない。plan を読む前の段階でどこまで確かめられるかを知れたのは収穫だった。また、Lambda のテストでは、`.py` の中身が同じ長さで書き換わると古いキャッシュが使われて結果が合わなくなることがあり、キャッシュを書かない設定にした。

### 実装 の記録

<!-- 実装まで進んだら書きます。 -->

<!-- 実装は、AWS に接続せずに手元でできたところまでを書いている。再デプロイはしていない。 -->

- 変更したところと理由：`simplechat/lambda/index.py` の `maxTokens` を 512 から 256 に変えた。回答が長くなりすぎるのを抑え、出力トークンの料金も減らせるかを見るため。
- plan の差分（最後の行と、変わるリソース）：plan は未実行。講義の表のとおり、`index.py` を変えると `aws_lambda_function.chat` の `source_code_hash` だけが更新される想定。手元で `index.py` の SHA-256 を取ると、変更前は先頭が `TxNrLxFmnjXnlrss`、変更後は `gHFL30Mxr6LKitPe` で、ハッシュが変わることだけは確認した。
- 変更の前後の結果（同じ質問での違い）：実際のモデルの回答は比べていない。偽物の Bedrock で、`invoke_model` に渡すリクエストの `maxTokens` が 512 から 256 に変わることを確認した。`git diff` は次の 1 行の変更だった。

```diff
-                "maxTokens": 512,
+                "maxTokens": 256,
```

- 戻し方と、戻した結果：`git restore simplechat/lambda/index.py` で戻した。ハッシュが `TxNrLxFmnjXnlrss` に戻り、`uv run pytest -q` が 36 件成功に戻ることを確認した。このブランチには変更を入れていない。

### 発展1 の記録

<!-- 発展1 まで進んだら書きます。API キーは書きません。 -->

- 接続先と、使ったモデル：
- API の仕様（認証・リクエストとレスポンスの形）：
- API キーの渡し方：
- 観測した失敗と、その原因・修正の根拠：
- 動作の結果（Lambda のログなど）：
- 元に戻した結果（発展2 に進む場合。plan の最後の行と、ログの `Using model:`）：

### 発展2 の記録

<!-- 発展2 まで進んだら書きます。plan やログは、必要な部分を貼り付けてかまいません（アカウント ID・メールアドレスは伏せます。plan は STEP 3 の手順 5 のコマンドの結果から貼ります）。 -->

- 2-1 判断の基準（Green を出す前に決めたもの）：
- 2-1 Green の変更：
- 2-1 各段階の plan の最後の行（エイリアス化・カナリア・切り替え・切り戻し）：
- 2-1 カナリアの結果（バージョンごとの回数、ログで見た違い）：
- 2-1 切り替えたか、切り戻したか、その理由：
- 2-1 切り戻しにかかった時間：
- 2-1 Terraform を通さずに切り戻したときの plan と、どちらにそろえたか：
- 2-2 使った AI と、指示（貼り付け）：
- 2-2 ① デプロイの報告と、自分の判断：
- 2-2 ② カナリアの状況の報告と、自分の判断：
- 2-2 ③ 切り替えの報告と、自分の判断：
- 2-2 AI の誤り・ルールに反した動き、自分で行った 2-1 との違い：

## 片付け

<!-- 宿題まで書き終え、もう AWS を使わないと決めたときに片付けて、この欄を書いて push します。
     期限を過ぎても発展を続ける場合は「後で行う」を選んで予定の時期を書き、片付けたらこの欄を書き直して push します。 -->

- 片付けの状況：AWS のリソースを作っていないので、片付けるものは無い
- `terraform destroy` の最後の行：実行していない
- state 用のバケットの削除（`delete-state-bucket.sh` の最後の行。バケット名に含まれるアカウント ID は伏せます）：バケットを作っていないので実行していない
