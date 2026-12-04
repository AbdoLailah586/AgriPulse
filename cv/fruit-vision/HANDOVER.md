# fruit-vision: ملف التسليم

## 1. المشروع
نظام CNN لمهمتين:
- **Ripeness:** الفاكهة `ripe` ولا `unripe`.
- **Fruiting:** هل فيه ثمار **ظاهرة** على الشجرة، مع alert.

Stack: Python, PyTorch, torchvision, ONNX, ONNX Runtime, OpenCV, pytest. الهيكل modular monolith.

## 2. الحالة الحالية
| الجزء | الحالة |
|---|---|
| هيكل المشروع و22 test | اتعمل، وعدّوا في بيئة التطوير |
| Pipeline كامل (prepare → benchmark) | متجرب على synthetic data من غير pretrained weights |
| Script ترتيب داتا Kaggle | متجرب على فولدرات مزيفة بنفس الشكل، مش على الداتا الحقيقية |
| Training حقيقي للنضج | **لسه** |
| مهمة الشجرة | **الكود العام و config بس، مفيش داتا ولا model** |

على جهاز Hazem (Ubuntu, Python 3.12, torch 2.13 + CUDA): أول تشغيل للـ tests طلع 19 passed و3 errors بسبب `onnxscript` الناقصة. بعد كده بدأ `run_ripeness.py` وكان بينزّل الداتا، ووقف هنا بسبب النت.

## 3. التشغيل (Ubuntu)
محتاج حوالي 15GB فاضية وإنترنت (الداتا حوالي 3.6GB + pretrained weights). الـ GPU اختياري.

```bash
unzip fruit-vision.zip && cd fruit-vision
python3 -m venv .venv && source .venv/bin/activate     # venv جديدة نضيفة
pip install --upgrade pip
pip install -e ".[train,camera,dev]"
pytest -q                                              # المتوقع: 22 passed
python run_ripeness.py 2>&1 | tee run.log
```

- من غير NVIDIA GPU، قبل `pip install -e` شغّل:
  `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`
- لو الداتا متحملة قبل كده: `python run_ripeness.py --source /path/to/dataset`
- لو kagglehub طلب login: اعمل API token من إعدادات حسابك على Kaggle.
- لو بتستخدم بيئة قديمة و`pytest` وقع بسبب plugin خارجي (حصل مع `deepeval`):
  `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q`
- لو الترتيب وقف في النص: امسح `data/raw/ripeness` وشغّل تاني.

## 4. بيحصل إيه
organize → prepare (validation, duplicates, group split) → train → evaluate → export ONNX → benchmark

الـ outputs في `artifacts/ripeness/`:
`best.pt`, `model.onnx`, `model.json`, `data_report.json`, `train_log.csv`, `evaluation.json`, `benchmark.json`

`model.onnx` لازم يفضل جنبه `model.json`.

## 5. الداتا وملاحظاتها
Dataset: https://www.kaggle.com/datasets/leftin/fruit-ripeness-unripe-ripe-and-rotten
(الـ license حسب نتيجة بحث: CC BY-SA 4.0، راجعه من الصفحة.)

- `fresh*` اعتبرناها `ripe`. **راجع عينات من الصور بعينك.**
- `rotten` مستبعدة.
- `dataset/dataset` نسخة متكررة، بنستخدم واحدة.
- بناخد الصور الأصلية بس، ونستبعد الـ augmented.
- الـ grouping تقديري: دقيقة الـ screenshot للـ ripe، وكل 20 رقم متتالي للـ unripe.
- **خطر مهم:** الـ ripe ملفات screenshots والـ unripe ملفات jpg مرقمة، فالغالب مصدرين مختلفين. الموديل ممكن يتعلم المصدر أو الخلفية بدل النضج. دقة عالية على الـ test لوحدها **مش دليل**.

## 6. الاختبار الحقيقي
صوّر 30 لـ 50 صورة بالموبايل (موز، تفاح، برتقال) بنفس الخلفيات للحالتين، ومتدخلهاش في الـ training:

```bash
# my_photos/ripe/*.jpg   my_photos/unripe/*.jpg
python scripts/test_photos.py my_photos
python -m fruitvision.cli predict --config configs/ripeness.yaml --source photo.jpg
python -m fruitvision.cli predict --config configs/ripeness.yaml --source 0    # الكاميرا
```

## 7. القرارات التقنية
- MobileNetV3-Small pretrained، output واحد مع `BCEWithLogitsLoss`.
- الـ threshold بيتختار على validation (target precision 0.90) ويتقاس على test.
- أقل من `min_confidence` (0.60) النتيجة `uncertain`.
- مفيش hue augmentation، لأن اللون هو علامة النضج.
- الـ inference بـ ONNX Runtime من غير PyTorch.
- `tests/test_architecture.py` بيحمي حدود الـ modules.

## 8. اللي ناقص
- [ ] Training النضج على الداتا الحقيقية ومراجعة `val_loss`.
- [ ] اختبار صور الموبايل وتحليل الأخطاء.
- [ ] مقارنة MobileNetV3 بـ EfficientNet-B0 / ResNet18 (من `model.arch` في الـ config، مع `output_dir` مختلف).
- [ ] Metrics لكل نوع فاكهة لوحده.
- [ ] داتا الشجر: المقترح CitDet (https://arxiv.org/html/2309.05645v3). تتقطع tiles: tile فيه ثمرة على الشجرة = `fruiting`، من غير أي box = `non_fruiting` (مع مراجعة عينة)، ثمار الأرض بس تتستبعد. **الـ converter لسه متكتبش.**
- [ ] Tiling وقت الـ inference لصور الشجر الكبيرة.
- [ ] Training وتقييم وexport لمهمة الشجرة، وضبط الـ alert.
- [ ] تحديد الـ hardware، وتجربة الكاميرا وRaspberry Pi / Jetson / CUDA.
- [ ] Benchmark على الجهاز المستهدف (الحالي بيقيس CPU بس، ومبيقيسش GPU).
- [ ] Deployment instructions والـ report النهائي والـ confusion matrix كصورة.

## 9. المطلوب ترجيعه بعد التدريب
`run.log` وفولدر `artifacts/ripeness/` كامل (مش محتاج تبعت الداتا).
