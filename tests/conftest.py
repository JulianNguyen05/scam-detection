import pytest


@pytest.fixture
def tiny_encoder(tmp_path):
    """Tạo encoder rất nhỏ, trọng số ngẫu nhiên, để kiểm thử không phải tải mô hình."""

    def build(kind: str, words: list[str], hidden: int = 16) -> dict:
        transformers = pytest.importorskip("transformers")
        from tokenizers import Tokenizer, models, pre_tokenizers

        vocab = ["<s>", "<pad>", "</s>", "<unk>", *words]
        raw = Tokenizer(models.WordLevel({w: i for i, w in enumerate(vocab)}, unk_token="<unk>"))
        raw.pre_tokenizer = pre_tokenizers.Whitespace()
        path = tmp_path / kind
        transformers.PreTrainedTokenizerFast(
            tokenizer_object=raw, pad_token="<pad>", unk_token="<unk>"
        ).save_pretrained(path)
        config = transformers.AutoConfig.for_model(
            kind,
            vocab_size=len(vocab),
            hidden_size=hidden,
            intermediate_size=hidden * 2,
            num_hidden_layers=1,
            num_attention_heads=2,
            max_position_embeddings=128,
            pad_token_id=1,
            bos_token_id=0,
            eos_token_id=2,
            cls_token_id=0,
            sep_token_id=2,
        )
        transformers.AutoModel.from_config(config).save_pretrained(path)
        return {"name": str(path)}

    return build
