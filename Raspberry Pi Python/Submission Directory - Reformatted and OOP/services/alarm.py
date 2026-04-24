import csv
from datetime import datetime, timedelta
import os

ALARM_STORAGE_PATH = "/home/pi/clockwise/alarms.csv"

class AlarmService:
    def __init__(self):
        self.alarms_cache = []
        self.current_alarm_index = 0

    def update_alarms(self, new_alarms):
        """Overwrite existing alarms if new data contains at least one alarm"""
        if not new_alarms:
            return False
            
        self.alarms_cache = new_alarms
        self._save_to_csv()
        self.current_alarm_index = 0
        return True

    def get_next_alarm_to_send(self):
        """Returns the next alarm to send, advancing the pointer if current alarm passed"""
        now = datetime.now()
        
        # If no alarms, return None
        if not self.alarms_cache:
            return None
            
        # Read from CSV if exists
        if not self.alarms_cache and os.path.exists(ALARM_STORAGE_PATH):
            self._load_from_csv()
            
        # Generate full schedule
        schedule = self._generate_schedule()
        if not schedule:
            return None
            
        # Find the first future alarm
        for i, alarm in enumerate(schedule):
            if alarm['datetime'] > now:
                self.current_alarm_index = i
                return self._format_alarm(alarm)
        
        # If all alarms passed, send the last one tomorrow
        last_alarm = schedule[-1]
        tomorrow = last_alarm['datetime'] + timedelta(days=1)
        self.current_alarm_index = len(schedule) - 1
        return self._format_alarm({
            'datetime': tomorrow,
            'original_alarm': last_alarm['original_alarm']
        })

    def _generate_schedule(self):
        """Generate chronological schedule of all alarms"""
        schedule = []
        today = datetime.now()
        
        for alarm in self.alarms_cache:
            alarm_time = datetime.strptime(alarm['time'], '%H:%M').time()
            
            for day_offset in range(7):  # Next 7 days
                target_date = today + timedelta(days=day_offset)
                target_day = target_date.strftime('%a').title()
                
                if target_day in alarm['days']:
                    schedule.append({
                        'datetime': datetime.combine(target_date.date(), alarm_time),
                        'original_alarm': alarm
                    })
        
        return sorted(schedule, key=lambda x: x['datetime'])

    def _format_alarm(self, alarm_event):
        return f"A:{alarm_event['datetime'].strftime('%H:%M/%d:%m:%Y')}"

    def _save_to_csv(self):
        """Save all alarms to CSV in chronological order"""
        schedule = self._generate_schedule()
        with open(ALARM_STORAGE_PATH, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['datetime', 'time', 'days', 'label'])
            for alarm in schedule:
                original = alarm['original_alarm']
                writer.writerow([
                    alarm['datetime'].isoformat(),
                    original['time'],
                    original['days'],
                    original.get('label', '')
                ])

    def _load_from_csv(self):
        """Load alarms from CSV storage"""
        try:
            with open(ALARM_STORAGE_PATH, 'r') as f:
                reader = csv.DictReader(f)
                self.alarms_cache = []
                for row in reader:
                    self.alarms_cache.append({
                        'time': row['time'],
                        'days': row['days'].split(','),
                        'label': row['label']
                    })
        except FileNotFoundError:
            pass