"""
Plain business English for the built-in checker.

CONCEPTS groups different words for the same thing ("lost-time injury" and
"safety"). `measure` concepts are things that can go up or down; `topic`
concepts are only areas of work. Words are matched whole, never as fragments:
"starters" does not contain "ART", and "maintain" does not contain "AI".
"""

CONCEPTS = {
    # name: (kind, phrases)
    'revenue': ('measure', ['revenue', 'sales', 'top line', 'topline']),
    'profit': ('measure', ['profit', 'profitability', 'patmi', 'ebit', 'ebitda', 'net income', 'earnings',
                           'margin', 'bottom line', 'break even', 'breakeven']),
    'return on capital': ('measure', ['roic', 'roe', 'roce', 'return on capital', 'return on equity',
                                      'return on invested capital', 'asset turn']),
    'cash': ('measure', ['cash', 'cash flow', 'fcf', 'working capital', 'receivables', 'dso', 'capex',
                         'capital expenditure', 'collections']),
    'cost': ('measure', ['cost', 'costs', 'expense', 'expenses', 'expenditure', 'opex', 'savings', 'overheads']),
    'safety': ('measure', ['safety', 'injury', 'injuries', 'fatality', 'fatalities', 'accident', 'accidents', 'hazard',
                           'hazards', 'near miss', 'near misses', 'lost time', 'ltifr', 'ltir', 'trir', 'sif']),
    'food safety': ('measure', ['food safety', 'foreign matter', 'foreign object', 'hygiene', 'contamination', 'haccp']),
    'emissions': ('measure', ['carbon', 'co2', 'emission', 'emissions', 'greenhouse', 'ghg', 'net zero',
                              'sustainability', 'sustainable', 'renewable', 'energy']),
    'customer satisfaction': ('measure', ['nps', 'net promoter', 'csat', 'customer satisfaction', 'client satisfaction',
                                          'voice of customer', 'voc', 'service level', 'service levels', 'sla', 'slas',
                                          'complaint', 'complaints', 'customer claims']),
    'punctuality': ('measure', ['on time', 'otp', 'punctuality', 'punctual', 'delay', 'delays', 'turnaround']),
    'processing time': ('measure', ['cycle time', 'lead time', 'processing time', 'waiting time']),
    'quality': ('measure', ['defect', 'defects', 'error rate', 'errors', 'rework', 'quality']),
    'productivity': ('measure', ['productivity', 'productive', 'efficiency', 'efficient', 'throughput', 'labour hours',
                                 'labor hours', 'man hours', 'manhours', 'utilisation', 'lean', 'six sigma',
                                 'continuous improvement', 'cost to serve']),
    'engagement': ('measure', ['engagement', 'engaged', 'morale', 'employee satisfaction', 'pulse survey']),
    'attrition': ('measure', ['attrition', 'staff turnover', 'employee turnover', 'staff retention',
                              'employee retention', 'talent retention', 'regretted leavers', 'regretted loss']),
    'market share': ('measure', ['market share', 'market position', 'market penetration']),
    'succession': ('measure', ['succession', 'successor', 'successors', 'leadership bench', 'bench strength', 'talent pipeline', 'critical role',
                               'critical roles']),
    'commercial wins': ('measure', ['contract win', 'contract wins', 'new business', 'renewal', 'renewals', 'tender',
                                    'tenders', 'rfp', 'new customers', 'new customer',
                                    'contract retention', 'customer retention']),
    'customer': ('topic', ['customer', 'customers', 'client', 'clients', 'passenger', 'passengers', 'key account',
                           'key accounts', 'account management']),
    'pricing': ('topic', ['price', 'prices', 'pricing']),
    'capability': ('topic', ['capability', 'capabilities', 'skill', 'skills', 'upskill', 'upskilling', 'reskill',
                             'reskilling', 'training', 'competency', 'competencies', 'workforce', 'talent',
                             'future ready', 'fluency']),
    'culture': ('topic', ['culture', 'values', 'inclusion', 'inclusive', 'diversity', 'mindset']),
    'automation and AI': ('topic', ['ai', 'artificial intelligence', 'machine learning', 'automation', 'automate',
                                    'automated', 'robotics', 'robots', 'orchestration']),
    'digital and data': ('topic', ['digital', 'digitalisation', 'digitisation', 'technology', 'technologies', 'data',
                                   'erp', 'crm', 'cloud', 'cyber', 'cybersecurity', 'tech']),
    'innovation': ('topic', ['innovation', 'innovative', 'new product', 'new products', 'new service', 'new services']),
    'compliance': ('topic', ['compliance', 'compliant', 'audit', 'regulatory', 'governance']),
}

# Appear in almost any goal or strategy, so sharing one proves nothing.
GENERIC = set("""
achieve achieved across action active activity add additional adopt agree aim all also annual annually any apply area
around as assist associate attain attend available average base based best better bring build business by can
carry centre champion change clear close closing collaborate come company complete completed completion conduct continue
continued continuous contribute contribution coordinate core corporate create critical current cut daily day days decrease
define deliver delivered delivery department deploy develop development direct division do double drive driven during each
effective effectively eliminate embed employee employees enable end enhance ensure enterprise establish every excellence
execute existing expand explore fiscal focus foster foundation foundations full function fy get global goal goals good
great group grow growth half halve have help high higher hold hour hours identify impact implement implementation
improve improved improvement increase individual initiative initiatives introduce job keep key kpi launch lead leader
leaders leading level levels lift line local lower maintain maintained make manage management manager managers maximise
measure measurable meet meeting meetings member members metric milestone milestones minimise minimum month monthly months more
move name new next number office one ongoing open operate operating operation operational operations optimise order
organisation organise other our over overall own owner participate peer people perform performance period person phase place
plan planning plans position prepare priority proactive process processes produce programme program progress project projects
promote provide quarter quarterly rate rates reach reduce reduction region regional regions regular report reporting
reports require required responsible result results retain review reviews role roles roll rollout run scale score secure
senior serve service services set share shared sharing site sites solution solutions staff standard standards start
station stations strategic strategy strengthen strong submit success successful successfully support sustain system
systems take target targets task tasks team teams the through time timely to top total track transform transformation
two three under unit units up update use using value vs week weekly well while win with within work working world year
years yearly zero january february march april may june july august september october november december
jan feb mar apr jun jul aug sep sept oct nov dec
""".split())

STOPWORDS = set("""
a an and are at be been but for from has if in into is it its no not of off on or per so than that their them then there
these they this those via was we were what when where which who will you your my i me us he she his her
""".split())

# What the goal says will happen. The first of these verbs in a goal decides
# whether it opens as a result or as an activity.
RESULT_VERBS = set("""
accelerate achieve attain boost bring cut decrease deliver double eliminate exceed expand gain generate grow halve improve
increase lift lower maximise minimise narrow raise reach reduce retain save secure shorten sustain triple win
""".split())

# These state a result on their own once there is a number: "win 3 new customers".
# "Deliver" and "achieve" do not ("deliver 5 workshops" is still an activity).
CHANGE_VERBS = set("""
boost cut decrease eliminate gain generate grow halve increase lift lower raise reduce retain save shorten triple win
""".split())

MEASURE_WORDS = set("""
accuracy adoption availability capacity cover coverage growth incident incidents index occupancy percentage rate rates
ratio score scores share time times tonnage uptime volume volumes yield
""".split())

ACTIVITY_VERBS = set("""
add adopt analyse arrange assist attend build chair close coach collaborate collect communicate compile complete conduct
coordinate create define deploy design develop distribute document draft establish explore facilitate finalise follow
handle help hold host identify implement install introduce issue join land launch lead learn maintain manage meet
mentor monitor move obtain open organise paint participate pass perform plan prepare present process produce provide
publish read recruit renovate repaint replace report research review roll run scale schedule send set share spend start
study submit support take teach test track train translate update upgrade use visit work write
""".split())

VAGUE_VERBS = set("""
champion contribute continue drive encourage engage enhance ensure explore foster help improve optimise participate promote
strengthen support work
""".split())

CONNECTORS = set("the a an and of to in for by with on at from our is are be this that as or within per via".split())
