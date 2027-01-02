"""Handwritten diagnostic cases, never training or independent evaluation data."""
CASES = [
 ("internet","The connection kept dropping during calls.","negative"),
 ("quietness","We heard traffic all night.","negative"),
 ("quietness","We loved the peaceful surroundings.","positive"),
 ("quietness","There is a quiet hours policy after ten.","neutral"),
 ("cleanliness","The sheets were stained and smelled terrible.","negative"),
 ("cleanliness","The cleaners did not do a good job.","negative"),
 ("cleanliness","The place was spotless.","positive"),
 ("location","Clean kitchen, great host.","unrelated"),
 ("internet","The studio was beautiful and bright.","unrelated"),
 ("internet","Wi-Fi is available.","neutral"),
 ("comfort","The bed was incredibly comfortable.","positive"),
 ("location","We loved being steps from the restaurants.","positive"),
 ("quietness","Beautiful kitchen and clean floors.","unrelated"),
 ("internet","Fast WiFi made it easy to work.","positive"),
 ("comfort","The mattress hurt my back.","negative"),
 ("internet","The Wi-Fi was fast but the street was loud.","positive"),
]
if __name__ == "__main__":
    from src.sentiment.judge import predict
    for a,s,y in CASES:
        print(y,predict(dict(aspect=a,sentence=s,split="train")),s,flush=True)
