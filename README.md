# AI Studio Agent

PhotoCraft → VectorCraft → 素材台帳の公開合成テストを別ランナーで順に処理します。画像加工には Illustration AI Studio の固定リビジョンにある MCP クライアントと、既存の digest 固定 GHCR イメージを使用します。元リポジトリには書き込みません。

各工程の結果は、検査済みの出力 SHA256 と Actions へのリンクを agent-state ブランチに記録します。GitHub Actions の Production Agent を実行すると公開テストを開始します。再開時は同じ session と最新の保存済み工程数を cursor に指定します。`config/control.json` の enabled を false にすると次の工程を停止します。handoff を false にすると自動引き継ぎを止めます。

ジョブの上限は4時間です。公開テストでは1工程ずつ引き継ぎを検証します。実際の4時間稼働、AI計画、非公開記憶、制作環境をまたぐ操作、サイト接続は今後の開発範囲です。公開状態のリポジトリに実案件データを投入しないでください。
