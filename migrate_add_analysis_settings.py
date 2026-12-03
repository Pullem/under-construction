#!/usr/bin/env python
"""Migration script to add case_analysis_settings table to existing databases."""

import mariadb
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))
from model.base import BASE_DIR


def get_db_config():
    """Read database config from config/mariadb.ini"""
    from configparser import ConfigParser
    config_path = BASE_DIR / "config" / "mariadb.ini"
    if not config_path.exists():
        print(f"Config file not found: {config_path}")
        return None
    
    parser = ConfigParser()
    parser.read(config_path)
    if not parser.has_section('database'):
        print("No [database] section in config")
        return None
    
    return dict(parser.items('database'))


def run_migration():
    db_config = get_db_config()
    if not db_config:
        print("Failed to load database config")
        return False
    
    # Ensure required keys
    required = ['host', 'user', 'password', 'port', 'database']
    for key in required:
        if key not in db_config:
            print(f"Missing required config key: {key}")
            return False
    
    try:
        conn = mariadb.connect(
            host=db_config['host'],
            port=int(db_config['port']),
            user=db_config['user'],
            password=db_config['password'],
            database=db_config['database']
        )
    except mariadb.Error as e:
        print(f"Database connection failed: {e}")
        return False
    
    try:
        cur = conn.cursor()
        
        # Create the case_analysis_settings table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS `case_analysis_settings` (
              `id` int(11) NOT NULL AUTO_INCREMENT,
              `case_id` int(11) NOT NULL,
              `ela_quality` int DEFAULT 85,
              `copymove_sensitivity` varchar(32) DEFAULT 'standard',
              `resample_block_size` int DEFAULT 32,
              `resample_cv_threshold` float DEFAULT 0.5,
              `jpeggrid_region` int DEFAULT 256,
              `jpeggrid_grid_threshold` float DEFAULT 0.045,
              `jpeggrid_deviation_ratio` float DEFAULT 0.10,
              `updated_at` timestamp NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
              PRIMARY KEY (`id`),
              UNIQUE KEY `uk_case` (`case_id`),
              CONSTRAINT `fk_cas_1` FOREIGN KEY (`case_id`) REFERENCES `cases` (`id`) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_uca1400_ai_ci
        """)
        
        conn.commit()
        print("Migration successful: case_analysis_settings table created/verified")
        
        # Optionally create default settings for existing cases
        cur.execute("SELECT id FROM `cases`")
        cases = cur.fetchall()
        for (case_id,) in cases:
            cur.execute("""
                INSERT IGNORE INTO `case_analysis_settings` (case_id)
                VALUES (?)
            """, (case_id,))
        
        conn.commit()
        print(f"Default settings created for {len(cases)} existing cases")
        
        return True
        
    except mariadb.Error as e:
        print(f"Migration failed: {e}")
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    success = run_migration()
    sys.exit(0 if success else 1)
