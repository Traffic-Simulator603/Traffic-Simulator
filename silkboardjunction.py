import pygame
import numpy as np
import sys
import random
from enum import Enum
import math

# Initialize Pygame
pygame.init()

# Constants for Silk Board Junction
WIDTH, HEIGHT = 1200, 900
FPS = 60
ROAD_COLOR = (60, 60, 60)
ROAD_MARKING_COLOR = (255, 255, 255)
INTERSECTION_COLOR = (50, 50, 50)
GRASS_COLOR = (80, 150, 80)
CAR_COLORS = [
    (220, 20, 60),  # Crimson red
    (30, 144, 255),  # Dodger blue
    (255, 215, 0),  # Gold
    (50, 205, 50),  # Lime green
    (255, 140, 0),  # Dark orange
    (138, 43, 226),  # Blue violet
    (255, 105, 180),  # Hot pink
    (0, 191, 255),  # Deep sky blue
    (255, 69, 0),  # Red-orange
    (0, 255, 127),  # Spring green
    (72, 61, 139),  # Dark slate blue
    (255, 20, 147),  # Deep pink
]
ROAD_WIDTH = 80
JUNCTION_CENTER = (WIDTH // 2, HEIGHT // 2)


class Direction(Enum):
    NORTH = 0  # From top, moving DOWN
    EAST = 1  # From right, moving LEFT
    SOUTH = 2  # From bottom, moving UP
    WEST = 3  # From left, moving RIGHT


class Road:
    def __init__(self, start, end, width=ROAD_WIDTH):
        self.start = start  # (x, y)
        self.end = end  # (x, y)
        self.width = width
        self.lanes = 2

    def length(self):
        dx = self.end[0] - self.start[0]
        dy = self.end[1] - self.start[1]
        return math.sqrt(dx * dx + dy * dy)

    def angle(self):
        dx = self.end[0] - self.start[0]
        dy = self.end[1] - self.start[1]
        return math.atan2(dy, dx)

    def contains_point(self, point, tolerance=20):
        """Check if a point is near this road"""
        px, py = point
        x1, y1 = self.start
        x2, y2 = self.end

        # Vector from start to end
        line_vec = (x2 - x1, y2 - y1)
        # Vector from start to point
        point_vec = (px - x1, py - y1)

        # Length of line segment squared
        line_len_sq = line_vec[0] ** 2 + line_vec[1] ** 2

        if line_len_sq == 0:
            # Start and end are same point
            return math.sqrt(point_vec[0] ** 2 + point_vec[1] ** 2) <= self.width / 2 + tolerance

        # Project point onto line
        t = max(0, min(1, (point_vec[0] * line_vec[0] + point_vec[1] * line_vec[1]) / line_len_sq))

        # Closest point on line
        closest_x = x1 + t * line_vec[0]
        closest_y = y1 + t * line_vec[1]

        # Distance from point to line
        distance = math.sqrt((px - closest_x) ** 2 + (py - closest_y) ** 2)

        return distance <= self.width / 2 + tolerance

    def get_point_at_distance(self, distance_from_start):
        """Get a point along the road at a given distance from start"""
        dx = self.end[0] - self.start[0]
        dy = self.end[1] - self.start[1]
        length = self.length()

        if length == 0:
            return self.start

        t = distance_from_start / length
        t = max(0, min(1, t))  # Clamp between 0 and 1

        x = self.start[0] + t * dx
        y = self.start[1] + t * dy

        return (x, y)

    def draw(self, screen, exclude_intersections=None):
        """Draw road, excluding intersection areas"""
        if exclude_intersections is None:
            exclude_intersections = []

        angle = self.angle()
        perp_angle = angle + math.pi / 2

        # Calculate road boundaries
        offset_x = math.cos(perp_angle) * (self.width / 2)
        offset_y = math.sin(perp_angle) * (self.width / 2)

        # Create polygon for road
        points = [
            (self.start[0] - offset_x, self.start[1] - offset_y),
            (self.start[0] + offset_x, self.start[1] + offset_y),
            (self.end[0] + offset_x, self.end[1] + offset_y),
            (self.end[0] - offset_x, self.end[1] - offset_y)
        ]

        # Draw the road polygon
        pygame.draw.polygon(screen, ROAD_COLOR, points)

        # Draw lane markings (skip near intersections)
        if self.length() > 100:
            num_markings = int(self.length() / 60)
            if num_markings > 1:
                for i in range(1, num_markings):
                    t = i / num_markings
                    point_distance = t * self.length()
                    point = self.get_point_at_distance(point_distance)

                    # Skip markings near intersections
                    skip = False
                    for intersect_pos, intersect_radius in exclude_intersections:
                        dist_to_intersect = math.sqrt((point[0] - intersect_pos[0]) ** 2 +
                                                      (point[1] - intersect_pos[1]) ** 2)
                        if dist_to_intersect < intersect_radius:
                            skip = True
                            break

                    if not skip and i % 2 == 0:  # Dashed line
                        mark_length = 30
                        mark_start = (
                            point[0] - math.cos(angle) * mark_length / 2,
                            point[1] - math.sin(angle) * mark_length / 2
                        )
                        mark_end = (
                            point[0] + math.cos(angle) * mark_length / 2,
                            point[1] + math.sin(angle) * mark_length / 2
                        )
                        pygame.draw.line(screen, ROAD_MARKING_COLOR, mark_start, mark_end, 2)


class Intersection:
    def __init__(self, center):
        self.center = center
        self.radius = ROAD_WIDTH * 0.8
        self.connected_roads = []

    def add_road(self, road):
        if road not in self.connected_roads:
            self.connected_roads.append(road)

    def is_point_in_intersection(self, point):
        """Check if a point is inside this intersection"""
        dist = math.sqrt((point[0] - self.center[0]) ** 2 + (point[1] - self.center[1]) ** 2)
        return dist < self.radius

    def get_connecting_roads(self, current_road):
        """Get all roads connected to this intersection except the current one"""
        return [road for road in self.connected_roads if road is not current_road]

    def draw(self, screen):
        # Draw intersection as a circle
        pygame.draw.circle(screen, INTERSECTION_COLOR,
                           (int(self.center[0]), int(self.center[1])),
                           int(self.radius))


class RoadNetwork:
    def __init__(self):
        self.roads = []
        self.intersections = []
        self.main_roads = []  # Store the original two main roads

    def add_road(self, new_road):
        """Add a road and find/create intersections"""
        self.roads.append(new_road)

        # Find intersections with existing roads
        intersections_to_check = []
        for existing_road in self.roads:
            if existing_road is new_road:
                continue

            intersect_point = self.find_intersection(existing_road, new_road)
            if intersect_point:
                intersections_to_check.append((intersect_point, existing_road, new_road))

        # Create or update intersections
        for intersect_point, road1, road2 in intersections_to_check:
            existing_intersection = None
            for intersection in self.intersections:
                if intersection.is_point_in_intersection(intersect_point):
                    existing_intersection = intersection
                    break

            if existing_intersection:
                existing_intersection.add_road(road1)
                existing_intersection.add_road(road2)
            else:
                new_intersection = Intersection(intersect_point)
                new_intersection.add_road(road1)
                new_intersection.add_road(road2)
                self.intersections.append(new_intersection)

    def find_intersection(self, road1, road2):
        """Find intersection point between two roads"""
        x1, y1 = road1.start
        x2, y2 = road1.end
        x3, y3 = road2.start
        x4, y4 = road2.end

        # Line intersection formula
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(denom) < 1e-10:
            return None  # Parallel lines

        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
        u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom

        if 0 <= t <= 1 and 0 <= u <= 1:
            x = x1 + t * (x2 - x1)
            y = y1 + t * (y2 - y1)

            # Verify point is within road widths
            if (road1.contains_point((x, y), tolerance=road1.width / 2) and
                    road2.contains_point((x, y), tolerance=road2.width / 2)):
                return (x, y)

        return None

    def find_intersection_at_point(self, point, tolerance=ROAD_WIDTH):
        """Find intersection at a given point"""
        for intersection in self.intersections:
            dist = math.sqrt((point[0] - intersection.center[0]) ** 2 +
                             (point[1] - intersection.center[1]) ** 2)
            if dist < tolerance:
                return intersection
        return None

    def find_connected_roads_at_point(self, point):
        """Find all roads connected at a point (including via intersections)"""
        connected_roads = []

        # First check if point is in an intersection
        intersection = self.find_intersection_at_point(point, ROAD_WIDTH * 1.5)
        if intersection:
            return intersection.connected_roads

        # Otherwise check for road endpoints
        for road in self.roads:
            dist_to_start = math.sqrt((point[0] - road.start[0]) ** 2 +
                                      (point[1] - road.start[1]) ** 2)
            dist_to_end = math.sqrt((point[0] - road.end[0]) ** 2 +
                                    (point[1] - road.end[1]) ** 2)

            if min(dist_to_start, dist_to_end) < ROAD_WIDTH * 1.5:
                connected_roads.append(road)

        return connected_roads

    def get_main_roads(self):
        """Get the two main roads (first two roads added)"""
        if len(self.roads) >= 2:
            return [self.roads[0], self.roads[1]]
        return self.roads

    def draw(self, screen):
        # First draw all intersections
        for intersection in self.intersections:
            intersection.draw(screen)

        # Then draw all roads, excluding intersection areas
        for road in self.roads:
            exclude_intersections = []
            for intersection in self.intersections:
                exclude_intersections.append((intersection.center, intersection.radius))
            road.draw(screen, exclude_intersections)


class SimpleCarAI:
    """Simple but effective AI for car decision making"""

    def __init__(self):
        self.has_split = False
        self.intersection_passed = None

    def should_split_at_intersection(self, intersection):
        """Determine if car should split at this intersection"""
        if self.has_split:
            return False

        if self.intersection_passed == intersection:
            return False

        return True

    def reset_decision(self):
        """Reset decision for next intersection"""
        self.has_split = False


class Vehicle:
    def __init__(self, x, y, direction, vehicle_type="car"):
        self.x = x
        self.y = y
        self.direction = direction
        self.type = vehicle_type
        self.current_road = None
        self.distance_on_road = 0
        self.target_road = None
        self.turning = False
        self.turn_progress = 0
        self.turn_radius = 40

        # Initialize AI
        self.ai = SimpleCarAI()

        # Vehicle dimensions
        if vehicle_type == "car":
            self.base_width = 18
            self.base_height = 11
            self.speed = random.uniform(2.0, 3.0)
            self.color = random.choice(CAR_COLORS)
        elif vehicle_type == "bus":
            self.base_width = 26
            self.base_height = 14
            self.speed = random.uniform(1.5, 2.5)
            self.color = (255, 69, 0)
        elif vehicle_type == "bike":
            self.base_width = 10
            self.base_height = 6
            self.speed = random.uniform(2.5, 3.5)
            self.color = (255, 255, 255)
        else:  # truck
            self.base_width = 22
            self.base_height = 16
            self.speed = random.uniform(1.5, 2.5)
            self.color = (105, 105, 105)

        self.display_width = self.base_width
        self.display_height = self.base_height
        self.original_speed = self.speed
        self.current_angle = 0
        self.entered_from_direction = direction  # Remember where we came from

    def find_initial_road(self, road_network):
        """Find the appropriate road when vehicle spawns"""
        # Get main roads
        main_roads = road_network.get_main_roads()

        # Determine which main road to use based on direction
        if self.direction == Direction.NORTH or self.direction == Direction.SOUTH:
            # Use vertical road
            for road in main_roads:
                # Check if road is roughly vertical
                angle = road.angle()
                if abs(math.cos(angle)) < 0.5:  # More vertical than horizontal
                    self.current_road = road
                    self.distance_on_road = self.calculate_distance_on_road(road)
                    self.current_angle = road.angle()
                    return True
        else:  # EAST or WEST
            # Use horizontal road
            for road in main_roads:
                # Check if road is roughly horizontal
                angle = road.angle()
                if abs(math.cos(angle)) > 0.5:  # More horizontal than vertical
                    self.current_road = road
                    self.distance_on_road = self.calculate_distance_on_road(road)
                    self.current_angle = road.angle()
                    return True

        # Fallback to any road
        if road_network.roads:
            road = road_network.roads[0]
            self.current_road = road
            self.distance_on_road = self.calculate_distance_on_road(road)
            self.current_angle = road.angle()
            return True

        return False

    def calculate_distance_on_road(self, road):
        """Calculate vehicle's distance along the road from start"""
        x1, y1 = road.start
        x2, y2 = road.end

        dx = x2 - x1
        dy = y2 - y1
        vx = self.x - x1
        vy = self.y - y1

        length_sq = dx * dx + dy * dy
        if length_sq == 0:
            return 0

        t = (vx * dx + vy * dy) / length_sq
        t = max(0, min(1, t))

        return t * math.sqrt(length_sq)

    def is_near_intersection(self, road_network):
        """Check if vehicle is near an intersection and return it"""
        if not self.current_road:
            return None

        current_pos = self.current_road.get_point_at_distance(self.distance_on_road)

        # Check all intersections
        for intersection in road_network.intersections:
            dist = math.sqrt((current_pos[0] - intersection.center[0]) ** 2 +
                             (current_pos[1] - intersection.center[1]) ** 2)
            if dist < ROAD_WIDTH * 1.5:
                return intersection

        return None

    def get_available_turns(self, road_network, intersection):
        """Get available turns at intersection"""
        if not self.current_road or not intersection:
            return []

        # Get roads connected to this intersection (excluding current road)
        connected_roads = [r for r in intersection.connected_roads if r is not self.current_road]

        return connected_roads

    def prepare_turn(self, next_road):
        """Prepare SMOOTH 90 degree turn to next road"""
        if not self.current_road or not next_road:
            return False

        self.turning = True
        self.turn_progress = 0
        self.target_road = next_road

        # Calculate turn start (closer to intersection for smoother turn)
        turn_start_dist = max(0, self.current_road.length() - 40)
        self.turn_start_pos = self.current_road.get_point_at_distance(turn_start_dist)
        self.turn_start_angle = self.current_road.angle()

        # Calculate turn end (start of next road, closer for smoother turn)
        self.turn_end_pos = next_road.get_point_at_distance(40)
        self.turn_end_angle = next_road.angle()

        return True

    def update_turn(self):
        """Update turn animation - SMOOTH 90 degree turns only"""
        if not self.turning:
            return False

        self.turn_progress += 0.08  # Faster turn speed for smoother animation

        if self.turn_progress >= 1:
            # Turn complete
            self.turning = False
            self.current_road = self.target_road
            self.distance_on_road = 30  # Start a bit into the new road
            self.current_angle = self.turn_end_angle
            self.target_road = None
            self.ai.reset_decision()  # Reset for next intersection
            return True

        # Smooth cubic interpolation for turn
        t = self.turn_progress
        # Ease in-out cubic for smoother motion
        t = t * t * (3 - 2 * t)

        # Interpolate position
        self.x = self.turn_start_pos[0] * (1 - t) + self.turn_end_pos[0] * t
        self.y = self.turn_start_pos[1] * (1 - t) + self.turn_end_pos[1] * t

        # Interpolate angle - always make it a 90 degree turn
        angle_diff = self.turn_end_angle - self.turn_start_angle
        # Normalize angle difference to be between -pi and pi
        while angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        while angle_diff < -math.pi:
            angle_diff += 2 * math.pi

        self.current_angle = self.turn_start_angle + angle_diff * t

        # Update display dimensions
        if abs(math.cos(self.current_angle)) > abs(math.sin(self.current_angle)):
            self.display_width = max(self.base_width, self.base_height)
            self.display_height = min(self.base_width, self.base_height)
        else:
            self.display_width = min(self.base_width, self.base_height)
            self.display_height = max(self.base_width, self.base_height)

        return False

    def move(self, vehicles, junction_center, traffic_level, road_network):
        # Handle turning animation
        if self.turning:
            self.update_turn()
            return None

        # Find initial road if not on one
        if not self.current_road:
            if not self.find_initial_road(road_network):
                # Simple movement if no road found
                if self.direction == Direction.NORTH:
                    self.y += self.speed
                elif self.direction == Direction.EAST:
                    self.x -= self.speed
                elif self.direction == Direction.SOUTH:
                    self.y -= self.speed
                elif self.direction == Direction.WEST:
                    self.x += self.speed
                return None

        # Check if approaching intersection for split decision
        intersection = self.is_near_intersection(road_network)
        split_car = None

        if intersection and self.ai.should_split_at_intersection(intersection):
            # Get available turns
            available_turns = self.get_available_turns(road_network, intersection)

            if len(available_turns) > 0:
                # Mark that we've split at this intersection
                self.ai.has_split = True
                self.ai.intersection_passed = intersection

                # Pick a random road to turn onto
                turn_road = random.choice(available_turns)

                # Create a clone that will turn
                split_car = self.clone()
                split_car.prepare_turn(turn_road)
                split_car.ai.has_split = True
                split_car.ai.intersection_passed = intersection

        # Calculate speed based on traffic
        base_speed = self.original_speed * (1.0 - traffic_level * 0.6)

        # Simple collision avoidance
        closest_distance = float('inf')
        for other in vehicles:
            if other is not self and other.current_road == self.current_road:
                if other.distance_on_road > self.distance_on_road:
                    distance_ahead = other.distance_on_road - self.distance_on_road
                    if distance_ahead < closest_distance:
                        closest_distance = distance_ahead

        # Adjust speed
        if closest_distance < 50:
            if closest_distance < 20:
                self.speed = base_speed * 0.2
            elif closest_distance < 35:
                self.speed = base_speed * 0.5
            else:
                self.speed = base_speed * 0.8
        else:
            self.speed = base_speed

        # Move along current road
        self.distance_on_road += self.speed

        # Check if reached end of road
        if self.distance_on_road >= self.current_road.length():
            # Check if we're on a main road - if so, just stop (will be deleted)
            main_roads = road_network.get_main_roads()
            if self.current_road in main_roads:
                # Don't transition - stay at end and will be deleted
                return split_car

            # For non-main roads, try to find next road
            current_pos = self.current_road.get_point_at_distance(self.distance_on_road)
            connected_roads = road_network.find_connected_roads_at_point(current_pos)
            connected_roads = [r for r in connected_roads if r is not self.current_road]

            if connected_roads:
                # Choose most aligned road
                current_angle = self.current_road.angle()
                best_road = None
                min_angle_diff = float('inf')

                for road in connected_roads:
                    road_angle = road.angle()
                    angle_diff = abs(((current_angle - road_angle + math.pi) % (2 * math.pi)) - math.pi)
                    if angle_diff < min_angle_diff:
                        min_angle_diff = angle_diff
                        best_road = road

                if best_road:
                    # Check if this is a significant turn
                    if min_angle_diff > math.pi / 6:  # More than 30 degrees
                        self.prepare_turn(best_road)
                    else:
                        # Straight transition
                        self.current_road = best_road
                        self.distance_on_road = 0
                        self.current_angle = best_road.angle()
                        self.ai.reset_decision()

        # Update position
        if self.current_road and self.distance_on_road < self.current_road.length():
            pos = self.current_road.get_point_at_distance(self.distance_on_road)
            self.x, self.y = pos
            self.current_angle = self.current_road.angle()

            # Update display dimensions
            if abs(math.cos(self.current_angle)) > abs(math.sin(self.current_angle)):
                self.display_width = max(self.base_width, self.base_height)
                self.display_height = min(self.base_width, self.base_height)
            else:
                self.display_width = min(self.base_width, self.base_height)
                self.display_height = max(self.base_width, self.base_height)

        return split_car

    def clone(self):
        """Create a clone of this vehicle"""
        new_car = Vehicle(self.x, self.y, self.direction, self.type)
        new_car.current_road = self.current_road
        new_car.distance_on_road = self.distance_on_road
        new_car.speed = self.speed
        new_car.original_speed = self.original_speed
        new_car.current_angle = self.current_angle
        new_car.color = self.color
        new_car.base_width = self.base_width
        new_car.base_height = self.base_height
        new_car.display_width = self.display_width
        new_car.display_height = self.display_height
        return new_car

    def is_off_screen(self):
        """Check if vehicle is completely off screen"""
        buffer = 50
        return (self.x < -buffer or self.x > WIDTH + buffer or
                self.y < -buffer or self.y > HEIGHT + buffer)

    def draw(self, screen):
        # Create rotated rectangle
        points = []
        half_width = self.display_width / 2
        half_height = self.display_height / 2

        # Define corners relative to center
        corners = [
            (-half_width, -half_height),
            (half_width, -half_height),
            (half_width, half_height),
            (-half_width, half_height)
        ]

        # Rotate corners
        cos_a = math.cos(self.current_angle)
        sin_a = math.sin(self.current_angle)

        for dx, dy in corners:
            rx = dx * cos_a - dy * sin_a
            ry = dx * sin_a + dy * cos_a
            points.append((self.x + rx, self.y + ry))

        # Draw vehicle
        pygame.draw.polygon(screen, self.color, points)

        # Draw windshield
        front_index = 0 if self.current_angle < -math.pi / 2 or self.current_angle > math.pi / 2 else 1
        front_points = [points[front_index], points[(front_index + 1) % 4]]
        back_points = [points[(front_index + 2) % 4], points[(front_index + 3) % 4]]

        windshield_color = (min(255, self.color[0] + 50),
                            min(255, self.color[1] + 50),
                            min(255, self.color[2] + 50))
        pygame.draw.polygon(screen, windshield_color, front_points + back_points[::-1], 2)


class SilkBoardJunction:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Silk Board Junction - CAR SPLITTING at Intersections!")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont('Arial', 20)
        self.big_font = pygame.font.SysFont('Arial', 36, bold=True)

        # Road network
        self.road_network = RoadNetwork()
        self.create_default_roads()

        # Drawing state
        self.drawing_road = False
        self.new_road_points = []

        # Traffic parameters
        self.vehicles = []
        self.spawn_timer = 0
        self.spawn_delay = 120  # 2 seconds at 60 FPS (120 frames)
        self.traffic_level = 0.7
        self.total_vehicles = 0
        self.vehicles_deleted = 0

        # Statistics
        self.splits_made = 0

        # NO initial vehicles - they will spawn naturally

    def create_default_roads(self):
        """Create the initial main roads"""
        center_x, center_y = JUNCTION_CENTER

        # Main horizontal road (East-West)
        horizontal_road = Road((0, center_y), (WIDTH, center_y))
        self.road_network.add_road(horizontal_road)
        self.road_network.main_roads.append(horizontal_road)

        # Main vertical road (North-South)
        vertical_road = Road((center_x, 0), (center_x, HEIGHT))
        self.road_network.add_road(vertical_road)
        self.road_network.main_roads.append(vertical_road)

    def spawn_vehicle(self):
        """Spawn 1 vehicle every 2 seconds from the two main roads"""
        self.spawn_timer += 1

        if self.spawn_timer >= self.spawn_delay:
            self.spawn_timer = 0

            # Spawn 1 car from either North or West
            direction = random.choice([Direction.NORTH, Direction.WEST])

            vehicle_type = random.choices(
                ["car", "bus", "bike", "truck"],
                weights=[8, 2, 4, 1]
            )[0]

            # Create brand new vehicle at spawn point
            if direction == Direction.NORTH:
                # Spawn at top of vertical road
                main_roads = self.road_network.get_main_roads()
                for road in main_roads:
                    angle = road.angle()
                    if abs(math.cos(angle)) < 0.5:  # Vertical road
                        vehicle = Vehicle(0, 0, direction, vehicle_type)
                        vehicle.current_road = road
                        vehicle.x = road.start[0] + random.randint(-15, 15)
                        vehicle.y = -50
                        vehicle.distance_on_road = 0
                        vehicle.current_angle = road.angle()
                        self.vehicles.append(vehicle)
                        self.total_vehicles += 1
                        break
            elif direction == Direction.WEST:
                # Spawn at left of horizontal road
                main_roads = self.road_network.get_main_roads()
                for road in main_roads:
                    angle = road.angle()
                    if abs(math.cos(angle)) > 0.5:  # Horizontal road
                        vehicle = Vehicle(0, 0, direction, vehicle_type)
                        vehicle.current_road = road
                        vehicle.x = -50
                        vehicle.y = road.start[1] + random.randint(-15, 15)
                        vehicle.distance_on_road = 0
                        vehicle.current_angle = road.angle()
                        self.vehicles.append(vehicle)
                        self.total_vehicles += 1
                        break

    def update_vehicles(self):
        # Move all vehicles and collect split cars
        new_vehicles = []
        vehicles_to_remove = []

        for vehicle in self.vehicles[:]:  # Create a copy to iterate
            split_car = vehicle.move(self.vehicles, JUNCTION_CENTER, self.traffic_level, self.road_network)

            if split_car:
                new_vehicles.append(split_car)
                self.splits_made += 1

            # Check if vehicle is off screen OR reached end of a main road
            if vehicle.is_off_screen() or self.reached_end_of_main_road(vehicle):
                vehicles_to_remove.append(vehicle)
                self.vehicles_deleted += 1

        # Remove vehicles
        for vehicle in vehicles_to_remove:
            if vehicle in self.vehicles:
                self.vehicles.remove(vehicle)

        # Add all split cars
        self.vehicles.extend(new_vehicles)
        self.total_vehicles += len(new_vehicles)

    def reached_end_of_main_road(self, vehicle):
        """Check if vehicle reached the end of a main road"""
        if not vehicle.current_road:
            return False

        # Check if on a main road
        main_roads = self.road_network.get_main_roads()
        if vehicle.current_road not in main_roads:
            return False

        # Check if at end of the road
        if vehicle.distance_on_road >= vehicle.current_road.length() - 10:
            return True

        return False

    def draw_roads(self):
        self.road_network.draw(self.screen)

        # Draw road being drawn
        if self.drawing_road and len(self.new_road_points) > 1:
            for i in range(len(self.new_road_points) - 1):
                start_pt = self.new_road_points[i]
                end_pt = self.new_road_points[i + 1]

                # Draw preview
                temp_road = Road(start_pt, end_pt)

                # Create semi-transparent surface for preview
                preview_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                angle = temp_road.angle()
                perp_angle = angle + math.pi / 2
                offset_x = math.cos(perp_angle) * (ROAD_WIDTH / 2)
                offset_y = math.sin(perp_angle) * (ROAD_WIDTH / 2)

                points = [
                    (start_pt[0] - offset_x, start_pt[1] - offset_y),
                    (start_pt[0] + offset_x, start_pt[1] + offset_y),
                    (end_pt[0] + offset_x, end_pt[1] + offset_y),
                    (end_pt[0] - offset_x, end_pt[1] - offset_y)
                ]

                pygame.draw.polygon(preview_surface, (*ROAD_COLOR, 180), points)
                pygame.draw.polygon(preview_surface, (255, 255, 255, 100), points, 2)
                self.screen.blit(preview_surface, (0, 0))

    def calculate_congestion_percentage(self):
        """Calculate overall congestion percentage"""
        vehicle_factor = min(1.0, len(self.vehicles) / 50) * 40

        if len(self.vehicles) > 0:
            total_speed_ratio = 0
            for vehicle in self.vehicles:
                speed_ratio = vehicle.speed / vehicle.original_speed
                total_speed_ratio += speed_ratio
            avg_speed_ratio = total_speed_ratio / len(self.vehicles)
            speed_factor = (1.0 - avg_speed_ratio) * 40
        else:
            speed_factor = 0

        roads_with_traffic = 0
        for road in self.road_network.roads:
            vehicles_on_road = sum(1 for v in self.vehicles if v.current_road == road)
            if vehicles_on_road > 0:
                roads_with_traffic += 1

        road_factor = (roads_with_traffic / max(1, len(self.road_network.roads))) * 20

        congestion_pct = min(100, vehicle_factor + speed_factor + road_factor + (self.traffic_level * 15))

        return int(congestion_pct)

    def draw_ui(self):
        # Draw UI background
        ui_surface = pygame.Surface((WIDTH, 100), pygame.SRCALPHA)
        ui_surface.fill((0, 0, 0, 200))
        self.screen.blit(ui_surface, (0, 0))

        bottom_ui = pygame.Surface((WIDTH, 60), pygame.SRCALPHA)
        bottom_ui.fill((0, 0, 0, 200))
        self.screen.blit(bottom_ui, (0, HEIGHT - 60))

        # Draw title
        title = self.big_font.render("SILK BOARD - CARS SPLIT AT INTERSECTIONS!", True, (255, 255, 0))
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 10))

        # Calculate statistics
        congestion_pct = self.calculate_congestion_percentage()

        # Draw congestion percentage
        if congestion_pct >= 80:
            color = (255, 50, 50)
            label = "EXTREME"
        elif congestion_pct >= 60:
            color = (255, 150, 50)
            label = "HEAVY"
        elif congestion_pct >= 40:
            color = (255, 255, 50)
            label = "MODERATE"
        elif congestion_pct >= 20:
            color = (150, 255, 50)
            label = "LIGHT"
        else:
            color = (50, 255, 50)
            label = "FREE FLOW"

        cong_text = self.font.render(f"Congestion: {congestion_pct}% ({label})", True, color)
        self.screen.blit(cong_text, (20, 50))

        # Draw traffic stats
        vehicles_text = self.font.render(f"Vehicles: {len(self.vehicles)}", True, (255, 255, 255))
        self.screen.blit(vehicles_text, (300, 50))

        splits_text = self.font.render(f"Splits made: {self.splits_made}", True, (100, 255, 100))
        self.screen.blit(splits_text, (450, 50))

        # Draw road stats
        road_text = self.font.render(f"Roads: {len(self.road_network.roads)}", True, (200, 200, 200))
        self.screen.blit(road_text, (620, 50))

        intersect_text = self.font.render(f"Intersections: {len(self.road_network.intersections)}", True,
                                          (200, 150, 255))
        self.screen.blit(intersect_text, (750, 50))

        # Draw bottom stats
        total_text = self.font.render(f"Total spawned: {self.total_vehicles}", True, (200, 200, 200))
        self.screen.blit(total_text, (20, HEIGHT - 40))

        deleted_text = self.font.render(f"Deleted: {self.vehicles_deleted}", True, (255, 100, 100))
        self.screen.blit(deleted_text, (250, HEIGHT - 40))

        # Show next spawn timer
        seconds_until_spawn = (self.spawn_delay - self.spawn_timer) // 60
        spawn_timer_text = self.font.render(f"Next spawn: {seconds_until_spawn}s", True, (100, 255, 255))
        self.screen.blit(spawn_timer_text, (450, HEIGHT - 40))

        # Draw drawing instructions
        if self.drawing_road:
            draw_text = self.font.render("Drawing... Click to add points, ENTER to finish, ESC to cancel",
                                         True, (255, 200, 100))
        else:
            draw_text = self.font.render(
                "Press D to draw new road | R to remove last road | C to clear all extra roads",
                True, (200, 255, 200))
        self.screen.blit(draw_text, (WIDTH // 2 - draw_text.get_width() // 2, HEIGHT - 20))

        # Draw controls
        controls = self.font.render("SPACE: Pause | +/-: Traffic | 1 car spawns every 2 seconds!",
                                    True, (255, 100, 255))
        self.screen.blit(controls, (WIDTH // 2 - controls.get_width() // 2, 80))

    def run(self):
        running = True
        paused = False

        while running:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_PLUS or event.key == pygame.K_EQUALS:
                        self.traffic_level = min(1.0, self.traffic_level + 0.05)
                    elif event.key == pygame.K_MINUS:
                        self.traffic_level = max(0.3, self.traffic_level - 0.05)
                    elif event.key == pygame.K_r and not self.drawing_road:
                        # Remove last added road (but not main roads)
                        if len(self.road_network.roads) > 2:
                            removed_road = self.road_network.roads.pop()
                            # Recreate intersections
                            self.road_network.intersections = []
                            for road in self.road_network.roads:
                                self.road_network.add_road(road)
                    elif event.key == pygame.K_d and not self.drawing_road:
                        # Start drawing a new road
                        self.drawing_road = True
                        self.new_road_points = [mouse_pos]
                    elif event.key == pygame.K_c and not self.drawing_road:
                        # Clear all extra roads (keep only main roads)
                        self.road_network.roads = self.road_network.main_roads.copy()
                        self.road_network.intersections = []
                        # Recreate intersection between main roads
                        for road in self.road_network.roads:
                            self.road_network.add_road(road)
                    elif event.key == pygame.K_ESCAPE and self.drawing_road:
                        # Cancel drawing
                        self.drawing_road = False
                        self.new_road_points = []
                    elif event.key == pygame.K_RETURN and self.drawing_road:
                        # Finish drawing road
                        if len(self.new_road_points) > 1:
                            for i in range(len(self.new_road_points) - 1):
                                start_pt = self.new_road_points[i]
                                end_pt = self.new_road_points[i + 1]

                                dx = end_pt[0] - start_pt[0]
                                dy = end_pt[1] - start_pt[1]
                                length = math.sqrt(dx * dx + dy * dy)

                                if length > 20:
                                    new_road = Road(start_pt, end_pt)
                                    self.road_network.add_road(new_road)

                        self.drawing_road = False
                        self.new_road_points = []

                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1 and self.drawing_road:
                        self.new_road_points.append(mouse_pos)

                elif event.type == pygame.MOUSEMOTION and self.drawing_road:
                    if self.new_road_points:
                        self.new_road_points[-1] = mouse_pos

            if not paused:
                self.update_vehicles()
                self.spawn_vehicle()

            # Draw everything
            self.screen.fill(GRASS_COLOR)
            self.draw_roads()

            # Draw vehicles
            for vehicle in self.vehicles:
                vehicle.draw(self.screen)

            self.draw_ui()

            if paused:
                pause_text = self.big_font.render("PAUSED", True, (255, 0, 0))
                self.screen.blit(pause_text,
                                 (WIDTH // 2 - pause_text.get_width() // 2,
                                  HEIGHT // 2 - pause_text.get_height() // 2))

            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    simulation = SilkBoardJunction()
    simulation.run()
