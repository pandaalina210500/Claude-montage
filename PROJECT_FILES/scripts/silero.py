import sys, torch, json
torch.set_num_threads(4)
model_path, jobs_file = sys.argv[1], sys.argv[2]
imp = torch.package.PackageImporter(model_path)
model = imp.load_pickle("tts_models", "model")
print('speakers:', getattr(model, 'speakers', None))
for job in json.load(open(jobs_file)):
    model.save_wav(text=job['text'], speaker=job['speaker'], sample_rate=48000, audio_path=job['out'],
                   put_accent=True, put_yo=True)
    print('ok', job['out'])
